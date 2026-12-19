"""No external connections. Exercise the runner across synthetic state transitions."""
import contextlib
from datetime import timedelta
from io import StringIO
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import operations
import ops_core
import ops_members
from operations_fixture import Server, STORES, CODE, UID, CATEGORY, SUPPLIER
from query_products import QueryError, Session

LINE = dict(barcode=CODE, quantity=2, cost='10.00')
BASE = dict(store='cw', supplierUid=SUPPLIER)
PO = dict(BASE, purchaseId='301', number='CG01')
ORDER = dict(BASE, action='purchase.create', key='create-order', reference='ORDER-123', basis='GBP-net',
             lines=[dict(LINE, quantity=6, gift=1)])
APPROVE = dict(PO, action='purchase.confirm', key='approve-order')
RECEIPT = dict(PO, action='purchase.receive', key='receive-first', reference='DELIVERY-1',
               lines=[dict(LINE, gift=1, receivedPaid=0, receivedGift=0)])
MOVE = dict(source='cw', destination='bow', lines=[LINE])
OUT = dict(MOVE, action='transfer.create', key='move-create', reference='MOVE-123', valuation='last')
DISPATCH = dict(MOVE, action='transfer.dispatch', key='move-send', outId='101', outUid='902', number='FLOW-101')
ARRIVE = dict(DISPATCH, action='transfer.receive', key='move-arrive', inId='102')
CARD = dict(store='london', number='EXAMPLE-001')
SIGNUP = dict(CARD, action='member.create', key='signup-card', categoryUid='801',
              profile=dict(name='Example', email='sample@example.invalid'))
DELETE = dict(CARD, action='member.delete', key='retire-card', id='902', uid='901',
              review=dict(sharedScope=True, noCoupons=True, noCountCards=True, historyChecked=True, numberRetired=True))
TARGET = dict(barcode=CODE, id='201', uid=UID)
EDIT = dict(action='product.update', store='cw', key='edit-product', target=TARGET,
            set=dict(name='Changed', addAliases=['00099']))
NEW = dict(action='product.create', store='london', key='create-product', template=dict(TARGET,id='101'),
           product=dict(barcode='000202', name='New item', buyPrice='5', sellPrice='15',
                        customerPrice='14', sellPrice2='12'))
PRICE = dict(action='price.create', key='test-price', stores=['cw','bow'],
             executeAt=(ops_core.now()+timedelta(days=7)).strftime('%Y-%m-%d 17:00'),
             lines=[dict(barcode=CODE, old='20.00', price='22', tiers={CATEGORY:'21'})])


class TestOperations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name)
        (self.project/'.pospal-stores.json').write_text(json.dumps(dict(origin='https://demo.pospal.cn',
            stores=STORES, sharedLogin=dict(store='london', block='master'))))
        self.server = Server()
        for mock in (patch.object(ops_core, 'resolve_credentials', lambda block, _: block),
                     patch.object(ops_core, 'OperationsSession', self.server.connect),
                     patch.object(ops_core, 'ProductReader', lambda parent, store, visible:
                                  self.server.connect('', store, True)),
                     patch('socket.create_connection', side_effect=AssertionError('network forbidden'))):
            mock.start()
            self.addCleanup(mock.stop)

    def do(self, job, apply=True):
        return operations.run(job, self.project, apply)['results'][0]

    def test_all_preflights_use_london_and_never_submit(self):
        for job in [ORDER, OUT, NEW, EDIT, SIGNUP, PRICE]:
            self.do(job, False)
        self.assertEqual(set(self.server.logins), {('10','master')})
        self.assertFalse(self.server.writes)
        self.assertFalse((self.project/'.pospal-operations').exists())

    def test_product_create_then_copy(self):
        result = self.do(NEW)
        self.assertEqual(result['uid'], '999')
        self.assertEqual(self.server.products['10']['stock'], 0)
        self.assertFalse(self.server.products['10']['customerPrices'])
        self.assertEqual(self.server.products['20']['stock'], 10)
        self.do(dict(action='product.copy', store='cw', key='copy-product',
                     source=dict(id='101', uid='999', barcode='000202')))
        self.assertEqual(self.server.products['20']['uid'], '999')
        self.assertEqual(self.server.products['20']['stock'], 0)
        self.assertEqual(self.server.products['30']['stock'], 10)
        self.assertEqual([w[0] for w in self.server.writes], ['10','10'])

    def test_alias_collision_disabled(self):
        self.server.products['30'].update(enable=0, productExtBarcodes=[dict(extBarcode='000202')])
        with self.assertRaisesRegex(QueryError, 'BARCODE_IN_USE'):
            self.do(NEW)
        self.assertFalse(self.server.writes)

    def test_product_edits_are_narrow_and_batch_reuses_logins(self):
        self.do([EDIT, dict(EDIT, key='another-edit', set=dict(description='Only this description'))])
        obj = self.server.products['20']
        self.assertEqual(obj['name'], 'Changed')
        self.assertEqual(obj['stock'], 10)
        self.assertEqual(obj['productExtBarcodes'], [dict(extBarcode='00099')])
        self.assertEqual(self.server.logins, [('10','master'),('20','cw')])
        with self.assertRaisesRegex(QueryError, 'JOB_FIELDS'):
            self.do(dict(EDIT, key='wrong-edit', set=dict(stock=55)))

    def test_schedule_only(self):
        self.assertEqual(self.do(PRICE)['state'], 'scheduled')
        self.assertEqual(len(self.server.writes), 1)
        rule = self.server.rules['401']
        self.assertEqual(rule['executionType'], '1')
        self.assertEqual(rule['assignUserIds'], ['20','30'])
        self.assertEqual(rule['products'][0]['presetPrice'], '22.00')
        self.assertEqual(rule['products'][0]['productCustomerPrices'][0]['price'], '21.00')
        self.assertEqual(self.server.products['20']['sellPrice'], 20)

    def test_schedule_rejects_early_and_mismatched_prices(self):
        with self.assertRaisesRegex(QueryError, 'FUTURE_LOCAL_TIME'):
            self.do(dict(PRICE, executeAt='2000-01-01 11:00'))
        self.server.products['30']['sellPrice'] = 21
        with self.assertRaisesRegex(QueryError, 'PRICE_CHANGED'):
            self.do(PRICE)
        self.assertFalse(self.server.writes)

    def test_schedule_lost_reply_reopens_by_key(self):
        self.server.timeout = True
        result = self.do(PRICE)
        self.assertTrue(result['responseUncertain'])
        self.assertEqual(result['ruleId'], '401')
        self.assertEqual(len(self.server.writes), 1)

    def test_transfer_complete_source_and_destination_ledgers(self):
        self.assertIsNone(self.do(OUT)['inId'])
        self.assertFalse(self.do(DISPATCH)['received'])
        self.assertEqual(self.server.products['30']['stock'], 10)
        self.assertTrue(self.do(ARRIVE)['received'])
        self.assertEqual([w[0] for w in self.server.writes], ['20','20','30'])
        self.assertEqual(self.server.writes[-1][-1], dict(stockFlowId='102'))
        self.assertEqual([self.server.products[k]['stock'] for k in STORES.values()], [10,8,12])
        self.assertTrue(self.do(dict(MOVE, action='transfer.inspect', outId='101'), False)['received'])
        with self.assertRaisesRegex(QueryError, 'INBOUND_IDENTITY'):
            self.do(dict(ARRIVE, key='second-receive'))

    def test_transfer_wrong_id_or_unrelated_purchase(self):
        self.do(OUT)
        self.do(DISPATCH)
        with self.assertRaisesRegex(QueryError, 'INBOUND_IDENTITY'):
            self.do(dict(ARRIVE, inId='101'))
        self.server.documents['102']['productPurchaseId'] = '301'
        with self.assertRaisesRegex(QueryError, 'TRANSFER_LINK'):
            self.do(ARRIVE)
        self.assertEqual(len(self.server.writes), 2)

    def test_transfer_scope_guards(self):
        with self.assertRaisesRegex(QueryError, 'SAME_STORE'):
            self.do(dict(OUT, destination='cw'))
        with self.assertRaisesRegex(QueryError, 'INSUFFICIENT'):
            self.do(dict(OUT, lines=[dict(LINE, quantity=11)]))
        self.server.workflow['ConfirmStockIn'] = 0
        with self.assertRaisesRegex(QueryError, 'COMBINED_WORKFLOW'):
            self.do(OUT)
        self.assertFalse(self.server.writes)

    def test_purchase_approval_partial_gift_then_remainder(self):
        self.assertEqual(self.do(ORDER)['status'], '待审核')
        self.assertEqual(self.do(APPROVE)['status'], '待入库')
        self.assertTrue(self.server.writes[1][-1]['eidtFile'])
        self.assertEqual(self.do(RECEIPT)['status'], '部分入库')
        self.assertEqual(self.server.products['20']['stock'], 13)
        self.assertEqual(self.do(dict(PO, action='purchase.inspect'), False)['lines'][CODE]['openPaid'], '4')
        with self.assertRaisesRegex(QueryError, 'PENDING_OR_DUPLICATE'):
            self.do(dict(RECEIPT, key='new-key-01'))
        with self.assertRaisesRegex(QueryError, 'RECEIPT_BASELINE'):
            self.do(dict(RECEIPT, key='new-key-02', reference='DELIVERY-2'))
        final = self.do(dict(RECEIPT, key='last-delivery', reference='DELIVERY-3',
                             lines=[dict(LINE, quantity=4, receivedPaid=2, receivedGift=1)]))
        self.assertEqual(final['status'], '已入库')
        self.assertEqual(self.server.products['20']['stock'], 17)
        self.assertFalse(self.server.writes[-1][-1]['continueNotifyWhenPending'])

    def test_purchase_auto_approval_and_overreceipt(self):
        self.server.auto = True
        self.do(ORDER)
        self.assertTrue(self.do(APPROVE)['alreadyApproved'])
        with self.assertRaisesRegex(QueryError, 'RECEIPT_RECONCILE'):
            self.do(dict(RECEIPT, lines=[dict(RECEIPT['lines'][0], gift=2)]))
        self.assertEqual(len(self.server.writes), 1)

    def test_partial_receipt_checks_unconfirmed_count_and_stock_preview(self):
        self.server.auto = True
        self.do(ORDER)
        snapshot = self.do(RECEIPT, False)['receiving'][CODE]
        self.assertEqual(snapshot, dict(paid=2, gift=1, before='10', after='13',
                                        openPaidAfter='4', openGiftAfter='0'))
        original = self.server.detail
        stale = original()['view']

        def inconsistent():
            detail = original()
            if self.server.received[0]:
                value = ops_core.decode(ops_core.Form(stale).rows[-1][0]['data-json'])
                before = value['unConfirmedStockFlowQuantity']
                detail['view'] = detail['view'].replace('unConfirmedStockFlowQuantity&quot;:4',
                    'unConfirmedStockFlowQuantity&quot;:' + str(before))
            return detail

        self.server.detail = inconsistent
        with self.assertRaisesRegex(QueryError, 'UNCONFIRMED_QUANTITY'):
            self.do(RECEIPT)
        with self.assertRaisesRegex(QueryError, 'JOURNAL_EXISTS'):
            self.do(RECEIPT)
        self.assertEqual(self.server.received, [2, 1])

    def test_inverted_movement_not_verified(self):
        self.server.auto = True
        self.do(ORDER)
        move = self.server.move

        def inverted(doc, direction):
            move(doc, direction)
            self.server.history['20'][-1]['updateQuantity'] *= -1

        self.server.move = inverted
        with self.assertRaisesRegex(QueryError, 'LEDGER_DELTA'):
            self.do(RECEIPT)
        self.assertEqual(self.server.products['20']['stock'], 13)

    def test_transfer_both_numbers_changed(self):
        self.do(OUT)
        self.do(DISPATCH)
        move = self.server.move

        def mismatch(doc, direction):
            move(doc, direction)
            for row in self.server.documents.values():
                row['orderNumber'] = 'DIFFERENT'

        self.server.move = mismatch
        with self.assertRaisesRegex(QueryError, 'TRANSFER_STATE'):
            self.do(ARRIVE)

    def test_unknown_result_checks_both_transfer_stages(self):
        self.do(OUT)
        self.server.timeout = True
        self.assertTrue(self.do(DISPATCH)['responseUncertain'])
        self.assertTrue(self.do(ARRIVE)['responseUncertain'])
        with self.assertRaisesRegex(QueryError, 'JOURNAL_EXISTS'):
            self.do(ARRIVE)
        self.assertEqual(len(self.server.writes), 3)

    def test_unknown_post_verified_without_resend(self):
        self.server.timeout = True
        result = self.do(ORDER)
        self.assertTrue(result['responseUncertain'] and result['verified'])
        with self.assertRaisesRegex(QueryError, 'JOURNAL_EXISTS'):
            self.do(ORDER)
        with self.assertRaisesRegex(QueryError, 'KEY_ALREADY_USED'):
            self.do(dict(ORDER, reference='something-else'))
        self.assertEqual(len(self.server.writes), 1)

    def test_member_create_update_read_and_delete(self):
        self.assertTrue(self.do(SIGNUP)['games']['initialized'])
        self.assertEqual(self.server.archive['baseCustomerArchives'][0]['CustomerValue'], ops_members.ZERO)
        self.do(dict(CARD, action='member.update', key='edit-card', uid='901', set=dict(remarks='Scoped note')))
        self.do(dict(CARD, action='member.contact', key='contact-card', uid='901', set=dict(name='Revised')))
        read = self.do(dict(CARD, action='member.get', fields=['name','remarks','uid']), False)
        self.assertEqual(read, dict(name='Revised', remarks='Scoped note', uid='901'))
        self.assertEqual(self.server.archive['privateCustomerArchives'][0]['CustomerValue'], 'private')
        self.assertTrue(self.do(DELETE)['deleted'])
        self.assertFalse(self.server.cards)
        for file in (self.project/'.pospal-operations').iterdir():
            self.assertEqual(file.stat().st_mode & 0o777, 0o600)
            self.assertNotIn(CARD['number'], file.read_text())
            self.assertNotIn('sample@example', file.read_text())

    def test_member_delete_restrictions(self):
        self.do(SIGNUP)
        with self.assertRaisesRegex(QueryError, 'MEMBER_UID'):
            self.do(dict(DELETE, uid='907'))
        with self.assertRaisesRegex(QueryError, 'DELETE_REVIEW'):
            self.do(dict(DELETE, review=dict(DELETE['review'], historyChecked=False)))
        self.server.cards[CARD['number']]['point'] = 1
        with self.assertRaisesRegex(QueryError, 'MEMBER_RIGHTS'):
            self.do(DELETE)
        self.assertEqual(len(self.server.writes), 2)

    def test_private_output_and_sanitized_errors(self):
        self.do(SIGNUP)
        path = self.project/'job.json'
        out = self.project/'member.json'
        ops_core.create_private(path, dict(CARD, action='member.get', fields=['email']))
        args = ['--project', str(self.project), '--job', str(path)]
        stdout, stderr = StringIO(), StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(operations.main(args), 2)
            self.assertEqual(operations.main(args + ['--out', str(out)]), 0)
            self.assertEqual(operations.main(args + ['--out', str(out)]), 2)
        self.assertNotIn('sample@example', stdout.getvalue()+stderr.getvalue())
        self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(out.read_text())['results'], [dict(email='sample@example.invalid')])

    def test_member_no_unsupported_fields_or_bulk_remove(self):
        with self.assertRaisesRegex(QueryError, 'JOB_FIELDS'):
            self.do(dict(SIGNUP, profile=dict(name='A', money=10)))
        with self.assertRaisesRegex(QueryError, 'SINGLE_JOB'):
            self.do([DELETE, DELETE])
        self.assertFalse(self.server.writes)

    def test_examples_parse(self):
        doc = (ROOT/'references/operations.md').read_text()
        examples = [json.loads(s) for s in re.findall(r'\x60{3}json\n(.*?)\n\x60{3}', doc, re.S)]
        self.assertGreaterEqual(len(examples), 15)
        self.assertTrue(all(j['action'] in operations.ACTIONS for j in examples))


class TestTransport(unittest.TestCase):
    def test_product_read_connections_are_scoped_and_keep_order(self):
        parent = ops_core.OperationsSession('https://demo.pospal.cn', '10')
        parent.visible_stores = frozenset(STORES.values())
        tasks = [('20', 1), ('30', 2), ('20', 3), ('10', 4)]

        def read(reader, store, value):
            self.assertEqual(reader.user_id, store)
            self.assertIsNot(reader.jar, parent.jar)
            with self.assertRaisesRegex(QueryError, 'READ_ONLY_ROUTE'):
                reader.request('/Product/SaveProduct', {})
            with self.assertRaisesRegex(QueryError, 'STORE_SCOPE'):
                reader.post('/Product/LoadProductSummary', {'userId': '40'})
            return value

        self.assertEqual(ops_core.product_reads(parent, tasks, read), [1,2,3,4])
        with self.assertRaisesRegex(QueryError, 'STORE_NOT_VISIBLE'):
            ops_core.product_reads(parent, tasks + [('40', 5)], read)
        parent.close()

    def test_operations_do_not_expand_read_only_query_routes(self):
        self.assertFalse(set(ops_core.WRITES.values()) & Session.POST)
        self.assertFalse(set(ops_core.WRITES.values()) & ops_core.OperationsSession.POST)
        ctx = ops_core.OperationsSession('https://demo.pospal.cn', '10')
        with self.assertRaisesRegex(QueryError, 'READ_ONLY_ROUTE'):
            ctx.request('/Customer/DeleteCustomer', {})
        headers = {}
        data = dict(customer=dict(number='A + B'), updateAttributes=[])
        self.assertEqual(json.loads(ctx._encode_body(ops_core.BASE_INFO,data,headers)), data)
        self.assertTrue(headers['Content-Type'].startswith('application/json'))
        self.assertIn('A+%2B+B', headers['Referer'])
        self.assertEqual(ctx._encode_body('/Product/SaveProduct', dict(flag=False), {}), b'flag=false')
        self.assertNotIn('/Product/BatchProductPriceSchedule', ops_core.WRITES.values())
        ctx.close()
