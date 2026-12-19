"""Synthetic PosPal API with separate actor identities, tables and ledgers."""
from copy import deepcopy
from html import escape
import json
from pathlib import Path

from zoneinfo import ZoneInfo
from ops_core import encode, now
from ops_members import PATTERN

STORES = {'london': '10', 'cw': '20', 'bow': '30'}
SEED = json.loads((Path(__file__).parent / 'product-variants-fixtures.json').read_text())['job']['sources'][0]['product']
CODE = '000101'
UID = '9007199254749009'
CATEGORY = '9007199254749011'
SUPPLIER = '701'
TEMPLATE = dict(SEED, name='Example', barcode=CODE, uid=UID, categoryUid='702',
                supplierUid=SUPPLIER, productUnitExchangeList=[], baseUnitName='', customerPrices=[
                    dict(categoryUid=CATEGORY, price=19, salable=1)], stock=10, productExtBarcodes=[],
                productimages=[], productTags=[], sellPrice=20, sellPrice2=25, customerPrice=19, buyPrice=10,
                productCommonAttribute={})
DEF = dict(userId='10', uid='911', attributeDataType=0, groupType=0, attributeKey='attribute6',
           attributeValue=encode(dict(title='Games', schema=dict(
               type='string', minLength=76, maxLength=76, pattern=PATTERN))))


def table(headers, rows):
    result = '<table><tr>' + ''.join('<th>' + h + '</th>' for h in headers) + '</tr>'
    for attrs, cells in rows:
        result += '<tr ' + ' '.join(f'{k}="{escape(str(v))}"' for k, v in attrs.items()) + '>'
        result += ''.join('<td>' + escape(str(v)) + '</td>' for v in cells) + '</tr>'
    return result + '</table>'


class Server:
    def __init__(self):
        self.products = {s: dict(deepcopy(TEMPLATE), id=s+'1', userId=s) for s in STORES.values()}
        self.cards, self.documents, self.rules = {}, {}, {}
        self.calls, self.logins, self.writes = [], [], []
        self.history = {s: [] for s in STORES.values()}
        self.order = None
        self.received = [0, 0]
        self.approved = False
        self.auto = False
        self.timeout = False
        self.workflow = dict(ConfirmStockIn=1, ConfirmStockOut=1)
        self.archive = dict(baseCustomerArchives=[dict(AttributeKey=DEF['attributeKey'],
            AttributeValue=DEF['attributeValue'], GroupType=0, AttributeDataType=0, CustomerValue=None)],
            privateCustomerArchives=[dict(AttributeKey='other', CustomerValue='private')])

    def connect(self, origin, actor, keep_alive):
        server = self

        class FakeSession:
            user_id = actor

            def login(self, credentials):
                server.logins.append((actor, credentials))

            def parent_scope(self, stores):
                assert actor == '10'
                return set(stores.values())

            def confirm_store(self):
                assert actor in ('20', '30')

            def request(self, path):
                return server.get(path)

            def post(self, path, form):
                server.calls.append((actor, path))
                return dict(successed=True, **deepcopy(server.read(path, form)))

            def submit(self, action, form):
                server.writes.append((actor, action, deepcopy(form)))
                result = server.save(actor, action, form)
                if server.timeout:
                    raise TimeoutError()
                return dict(successed=True, **result)

            def close(self):
                pass

        return FakeSession()

    def get(self, route):
        stores = encode([dict(value=v) for v in STORES.values()])
        if route == '/Product/ProductPriceScheduleOrder':
            stamp = now().astimezone(ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d %H:%M:%S')
            return 'var dbRule=' + encode(dict(createdDatetime=stamp))
        if route == '/ProductPurchase/AddNewProductPurchase':
            cfg = encode(dict(IsAudit=False, hasTax=False, IsChainStoreSupply=False, CanAuditProductPurchase=True,
                              ProductPurchaseOrderAuditEnabled=True, ForceLimitSupplierProduct=False,
                              RequireProductPurchaseDeliveryDate=False))
            return ('<script>dbPurchase={"id":"0","userId":"0","limitSupplierProduct":1};var constCfg=' + cfg
                    + ';var storeOptions=' + stores + ';</script><div id="orderNumber" data="CG01"></div>'
                    '<input id="pp_createdDatetime" value="2030-03-01 10:00"><input id="pp_rationBeginDate">'
                    '<input id="pp_deliveryDate">')
        if route == '/StockFlow/StockFlowOut':
            return ('<input id="stockFlowUid" value="902"><div class="btnCreateStockFlowOut" data-flag="1" '
                    'data="1"></div><script>var storeOutOptions=' + stores + ';var storeInOptions=' + stores + ';</script>')
        if route == '/Customer/Manage':
            return 'var categorys=' + encode([dict(uid='801', txtUid='801', name='Basic', userId='10',
                                                  discountType=0, discount=100, enable=1)])
        if route == '/Customer/CustomerBaseSetting':
            return 'var customerArchives=' + encode([DEF])
        if route.startswith('/CustomerReport/CustomerDetail?'):
            return ''.join(f'<input id="{k}" value="{escape(encode(v))}">' for k, v in self.archive.items())
        raise AssertionError(route)

    def order_table(self):
        rows = []
        if self.order:
            attrs = dict(data='301', **{'data-uid': '302', 'data-ordernumber': 'CG01',
                                        'data-userid': '20', 'data-supplieruid': SUPPLIER})
            line = self.order['items'][0]
            status = '待入库' if self.approved else '待审核'
            if sum(self.received):
                status = '已入库' if sum(self.received) == line['quantity'] + line['giftQuantity'] else '部分入库'
            rows.append((attrs, ['CG01', status, sum(self.received), 'reviewer', 'time', self.order['remarks']]))
        return table(['采购订单号', '订单状态', '实收量', '审核人', '审核时间', '备注'], rows)

    def detail(self):
        line = self.order['items'][0]
        qty, gift = line['quantity'], line['giftQuantity']
        item = dict(line, productPurchaseUserId='20', productPurchaseUid='302', enableBatch=0,
                    enableSN=0, ProductUnitExchangeList=[], StockFlowQuantity=0)
        current = dict(quantity=qty, giftQuantity=gift, stockFlowQuantity=self.received[0],
                       stockFlowGiftQuantity=self.received[1], productEnable=1,
                       unConfirmedStockFlowQuantity=qty+gift-sum(self.received))
        return dict(exData=dict(viewModel=dict(id='301', orderNumber='CG01', items=[item], productPurchaseFiles=[])),
                    wf=dict(OrderAudit=1, ConfirmStockIn=0),
                    view=table([], [({'data-json': encode(current), 'data-barcode': CODE}, [])]))

    def read(self, path, form):
        route = path.split('/')[-1]
        if route == 'FindProduct':
            return dict(product=next(p for p in self.products.values() if p['id'] == form['productId']))
        if route in ('LoadProductsByPage', 'LoadProductSummary'):
            p = self.products[form['userId']]
            ok = form['enable'] == p['enable'] and form['keyword'] in (
                [p['barcode']] + [a['extBarcode'] for a in p['productExtBarcodes']])
            return dict(totalRecord=int(ok), contentView=f'<tr data="{p["id"]}" data-uid="{p["uid"]}"></tr>' if ok else '')
        if route == 'LoadProductPriceScheduleList':
            return dict(view=table(['备注'], [({'data': k}, [r['remark']]) for k,r in self.rules.items()]))
        if route == 'FindProductPriceSchedule':
            return dict(rule=self.rules[form['ruleId']])
        if route == 'LoadUserProcessSetting':
            return dict(wf=dict(StockFlowOut=self.workflow))
        if route == 'LoadStockFlowJson':
            return dict(stockFlow=self.documents[form['stockFlowId']])
        if route in ('LoadStockFlowByPage', 'LoadStockFlowSummary'):
            rows = []
            for doc in self.documents.values():
                if doc['toUserId'] != form['userId']:
                    continue
                rows.append(({'data': doc['id'], 'data-typenumber': doc['stockflowTypeNumber']},
                             [doc['orderNumber'], doc['sn'], doc['remarks'], 'CG01' if 'productPurchaseId' in doc else '',
                              '已完成进货' if doc['confirmed'] else '待确认']))
            return dict(totalRecord=len(rows), contentView=table(['新货流单号', '货流单号', '备注', '采购单据号', '状态'], rows))
        if route in ('LoadProductPurchaseSummary', 'LoadProductPurchaseByPage'):
            return dict(totalRecord=int(bool(self.order)), contentView=self.order_table())
        if route == 'FindProductPurchaseWithItems':
            return self.detail()
        if route == 'LoadStockChangeHistory':
            return dict(stockChangeLogs=self.history[form['userId']])
        if route == 'LoadCustomerSummary':
            return dict(totalRecord=int(form['keyword'] in self.cards))
        if route == 'FindCustomer':
            return dict(customer=self.cards[form['number']])
        raise AssertionError(route)

    def new_flow(self, docid, store, kind, body):
        i = body['items'][0]
        purchase = 'fromUserId' not in body
        doc = dict(id=docid, uid=body.get('uid', '905'), toUserId=store, stockflowTypeNumber=kind,
                   remarks=body['remarks'], confirmed=0, orderNumber='FLOW-'+docid, sn='SN-'+docid,
                   stockFlowExt=dict(rationPriceType=body.get('rationPriceType'), supplierUid=SUPPLIER),
                   stockFlowItems=[dict(productUid=UID, barcode=CODE, stockflowid=docid, supplierUid=SUPPLIER,
                     updateStock=i['quantity'], buyPrice=i['buyPrice'], amount=10*int(i['quantity']),
                     stockFlowItemExt=dict(giftBaseUnitQuantity=i.get('giftQuantity', 0)))])
        if purchase:
            doc['productPurchaseId'] = '301'
        else:
            doc['nextStockFlowUserId'] = body['toUserId']
        self.documents[docid] = doc
        return doc

    def move(self, doc, direction):
        store = doc['toUserId']
        item = doc['stockFlowItems'][0]
        qty = int(item['updateStock']) + item['stockFlowItemExt']['giftBaseUnitQuantity']
        doc['confirmed'] = 1
        self.products[store]['stock'] += direction * qty
        self.history[store].append(dict(productUid='0', linkKey=doc['sn'], updateQuantity=qty,
            changeType='stockOut' if direction < 0 else 'stockIn', stockflowTypeNumber=doc['stockflowTypeNumber']))

    def save(self, actor, action, form):
        if action.startswith('product.'):
            copy = action == 'product.copy'
            p = json.loads(form['productsJson'])[0] if copy else json.loads(form['productJson'])
            store = form['userId'] if copy else actor
            original = self.products[store]
            uid = self.products[actor]['uid'] if copy or action == 'product.update' else '999'
            self.products[store] = dict(original, **p)
            self.products[store].update(userId=store, id=original['id'], uid=uid)
            return dict(productUid=uid)
        if action == 'price.create':
            rule = {k[5:-1]: v for k, v in form if k.startswith('rule[')}
            rule.update(assignUserIds=[v for k,v in form if k == 'rule[assignUserIds][]'], id='401', state=0,
                        products=json.loads(dict(form)['productDiscounts']))
            for row in rule['products']:
                row['productTxtUid'] = row.pop('productUid')
                for tier in row['productCustomerPrices']:
                    tier['customerCategoryTxtUid'] = tier.pop('customerCategoryUid')
            self.rules['401'] = rule
            return dict(ruleId='401')
        if action == 'transfer.create':
            body = json.loads(form['stockOrderJson'])
            self.new_flow('101', body['fromUserId'], 13, body)
        elif action == 'transfer.dispatch':
            out = self.documents[form['stockFlowOutId']]
            self.move(out, -1)
            out['nextStockFlowId'] = '102'
            arrival = dict(deepcopy(out), id='102', uid='903', prevStockFlowId='101', toUserId='30',
                           confirmed=0, stockflowTypeNumber=12)
            arrival['stockFlowItems'][0]['stockflowid'] = '102'
            self.documents['102'] = arrival
        elif action == 'transfer.receive':
            self.move(self.documents[form['stockFlowId']], 1)
        elif action == 'purchase.create':
            self.order = json.loads(form['productPurchaseJson'])
            self.approved = self.auto
            return dict(purchaseId='301')
        elif action == 'purchase.confirm':
            self.approved = True
        elif action == 'purchase.receive':
            body = json.loads(form['stockOrderJson'])
            i = body['items'][0]
            self.received[0] += i['quantity']
            self.received[1] += i['giftQuantity']
            sfid = str(501 + len(self.documents))
            self.move(self.new_flow(sfid, actor, 12, body), 1)
            return dict(sfId=sfid)
        elif action in ('member.create', 'member.contact'):
            obj = json.loads(form['customerJson'])
            self.cards[obj['number']] = dict(obj, uid='901', id='902', userId=actor)
        elif action in ('member.initialize', 'member.update'):
            c = form['customer']
            self.cards[c['number']].update(c)
            if form['updateAttributes']:
                self.archive['baseCustomerArchives'][0].update(form['updateAttributes'][0])
        elif action == 'member.delete':
            del self.cards[form['number']]
        else:
            raise AssertionError(action)
        return {}
