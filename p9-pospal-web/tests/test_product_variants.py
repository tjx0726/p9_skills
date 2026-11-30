import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import product_variants as variants
from query_products import QueryError

FIXTURE = json.loads((Path(__file__).parent / 'product-variants-fixtures.json').read_text())


class FakeApi:
    def __init__(self, job):
        self.job = copy.deepcopy(job)
        self.products = {p['product']['id']: copy.deepcopy(p['product']) for p in job['sources']}
        self.writes, self.next_id, self.new_uids = [], 9000, {}
        self.fail_after_write = None
        self.corrupt_member_binding = False

    def confirm_store(self):
        return {'userId': self.job['scope']['operationUserId']}

    def envelope(self, product):
        return {'successed': True, 'product': copy.deepcopy(product), 'caseproductItems': [],
                'moreSpecProducts': [{'productId': p['id'], 'barcode':p['barcode']} for p in self.products.values()
                    if p['attribute5'] == product['attribute5'] and p['userId'] == product['userId'] and p['id'] != product['id']]}

    def matches(self, form):
        return [p for p in self.products.values() if p['userId'] == form['userId'] and p['enable'] == form['enable']
                and (form['keyword'] in p['barcode'] or any(form['keyword'] in x['extBarcode'] for x in p['productExtBarcodes']))]

    def post(self, route, form):
        if route == '/Account/LoadSubStoresWithGradeDDLJson':
            return {'successed': True, 'stores': [{'id': s} for s in self.job['scope']['storeIds']]}
        if route == '/Product/FindProduct':
            return self.envelope(self.products[str(form['productId'])])
        if route == '/Product/LoadProductSummary':
            return {'successed': True, 'totalRecord': len(self.matches(form))}
        if route == '/Product/LoadProductsByPage':
            subset = self.matches(form)[(form['pageIndex']-1)*100:form['pageIndex']*100]
            return {'successed': True, 'contentView': ''.join(f'<tr data="{p["id"]}" data-uid="{p["uid"]}"></tr>' for p in subset)}
        if route not in ('/Product/SaveProducts', '/Product/CopyNewProductsToStores'):
            raise AssertionError('Unexpected route: ' + route)
        self.writes.append((route, copy.deepcopy(form)))
        store = form.get('userId', self.job['scope']['operationUserId'])
        payload = json.loads(form['productsJson'])
        for row in payload:
            if row['id'] != '0':
                product = self.products[row['id']]
                # Simulate native replacement of membership rows, including generated IDs.
                product['customerPrices'] = self.native_tiers(row['customerPrices'])
                continue
            spec = next(s for s in self.job['specifications'] if s['barcode'] == row['barcode'])
            source = next(p for p in self.products.values() if p['userId'] == store and p['uid'] == spec['sourceUid'])
            product = copy.deepcopy(source)
            self.next_id += 1
            self.new_uids.setdefault(row['barcode'], str(9007199254790000 + len(self.new_uids)))
            for key, value in row.items():
                if key not in ('id','userId','productUnitExchangeList','productCommonAttribute'):
                    product[key] = copy.deepcopy(value)
            product.update(id=str(self.next_id), userId=store, uid=self.new_uids[row['barcode']],
                           supplierRangeList=[{'fromProductDefault':True}])
            product['customerPrices'] = self.native_tiers(row['customerPrices'])
            product['productCommonAttribute'] = {**copy.deepcopy(row['productCommonAttribute']), 'brandTxtUid':''}
            for k in ('sellPrice','customerPrice','sellPrice2'):
                product[k] = float(product[k])
            self.products[product['id']] = product
        if self.fail_after_write == len(self.writes):
            raise TimeoutError('Synthetic timeout after a successful write')
        return {'successed':True}

    def native_tiers(self, tiers):
        return [{'categoryUid': '0' if self.corrupt_member_binding else t.get('categoryUid','0'),
                 'customerUid':t.get('customerUid','0'), 'price':float(t['price']), 'salable':t['salable'],
                 'id':str(n+7000),'customerUserId':'100'} for n,t in enumerate(tiers)]


class VariantTests(unittest.TestCase):
    def setUp(self):
        self.job = copy.deepcopy(FIXTURE['job'])
        self.plan = variants.prepare_plan(self.job)
        self.api = FakeApi(self.job)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.journal = Path(self.temp.name) / 'journal.json'

    def test_shared_plan_preserves_defaults_stock_cost_units_and_exact_ids(self):
        self.assertEqual(len(self.plan['actions']), 3)
        self.assertEqual([a['route'] for a in self.plan['actions']], FIXTURE['expected']['writeRoutes'])
        for action in self.plan['actions']:
            for new in action['newProducts']:
                self.assertEqual(new['stock'], 0)
                self.assertEqual(new['attribute7'], '0')
                self.assertEqual(new['sellPrice'], '19.99')
                self.assertEqual(len(new['customerPrices']), 2)
                self.assertEqual(new['productExtBarcodes'], [])
                self.assertTrue(all(int(t['categoryUid']) > 2**53 for t in new['customerPrices']))
        self.assertEqual(self.plan['actions'][0]['products'][0]['stock'], 2)
        self.assertNotEqual(self.plan['actions'][0]['newProducts'][0]['buyPrice'], self.plan['actions'][1]['newProducts'][0]['buyPrice'])
        copy_form = variants.save_fields(self.plan,self.plan['actions'][1])
        self.assertEqual(copy_form['fromUserId'],'100')
        self.assertEqual(copy_form['userId'],'200')
        self.assertEqual(len(json.loads(copy_form['productsJson'])),2)

    def test_new_catalog_metadata_comes_from_source_with_target_cost_and_units(self):
        for source in self.job['sources']:
            if source['product']['userId']!='100':
                source['product']['attribute10']='SYNTH-TARGET-ONLY'
                source['product']['productCommonAttribute']['isNewly']=0
        self.job['specifications'][0]['pinyin']='synthetic_draw'
        plan=variants.prepare_plan(self.job)
        source,target=plan['actions'][0]['newProducts'][0],plan['actions'][1]['newProducts'][0]
        self.assertEqual(source['attribute10'],target['attribute10'])
        self.assertEqual(source['productCommonAttribute'],target['productCommonAttribute'])
        self.assertEqual(target['pinyin'],'synthetic_draw')
        self.assertNotEqual(source['buyPrice'],target['buyPrice'])
        self.assertNotEqual(source['productUnitExchangeList'],target['productUnitExchangeList'])

    def test_zero_customer_uid_binds_category_for_numeric_and_string_zero(self):
        for zero in ('0', 0):
            tier = variants.member_prices([{'categoryUid':'9007199254743001','customerUid':zero,'price':'2','salable':1}])[0]
            self.assertEqual(tier,{'categoryUid':'9007199254743001','price':'2.00','salable':1})

    def test_individual_override_preserved_on_existing_default(self):
        tiers = self.plan['actions'][0]['products'][0]['customerPrices']
        self.assertIn({'customerUid':'9007199254744001','price':'33.00','salable':0},tiers)
        self.assertFalse(any('customerUid' in x for x in self.plan['actions'][0]['newProducts'][0]['customerPrices']))

    def test_all_zero_or_ambiguous_membership_rejected(self):
        for category, customer in [('0','0'),('1','2')]:
            with self.assertRaisesRegex(QueryError,'MEMBER_ASSOCIATION'):
                variants.member_prices([{'categoryUid':category,'customerUid':customer,'price':'2'}])

    def test_omitted_empty_native_fields_and_wrong_session_identity(self):
        p=copy.deepcopy(self.job['sources'][0]['product'])
        for key in ('shelfLife','maxStock','minStock'):p.pop(key)
        result=variants.writable_product(p)
        self.assertEqual(result['shelfLife'],'');self.assertEqual(result['maxStock'],'');self.assertEqual(result['minStock'],'')
        self.api.confirm_store=lambda:{'userId':'200'}
        with self.assertRaisesRegex(QueryError,'STORE_MISMATCH'):variants.execute_plan(self.api,self.plan,self.journal)
        self.assertFalse(self.api.writes)

    def test_create_and_copy_only_new_variants_then_read_only_recovery(self):
        result = variants.execute_plan(self.api,self.plan,self.journal)
        self.assertTrue(result['verified']); self.assertEqual(len(result['records']),6)
        self.assertEqual([r for r,_ in self.api.writes],FIXTURE['expected']['writeRoutes'])
        recovery = variants.execute_plan(self.api,self.plan,self.journal)
        self.assertTrue(recovery['verified']); self.assertTrue(recovery['readOnlyRecovery'])
        self.assertEqual(len(self.api.writes),3)
        self.assertEqual(self.journal.stat().st_mode & 0o777,0o600)

    def test_timeout_after_create_never_replays_the_write(self):
        self.api.fail_after_write = 1
        with self.assertRaises(TimeoutError): variants.execute_plan(self.api,self.plan,self.journal)
        recovery = variants.execute_plan(self.api,self.plan,self.journal)
        self.assertFalse(recovery['verified']); self.assertEqual(len(recovery['missing']),4)
        self.assertEqual(len(self.api.writes),1)

    def test_timeout_after_last_copy_can_be_verified_without_resubmission(self):
        self.api.fail_after_write = 3
        with self.assertRaises(TimeoutError): variants.execute_plan(self.api,self.plan,self.journal)
        self.assertTrue(variants.execute_plan(self.api,self.plan,self.journal)['verified'])
        self.assertEqual(len(self.api.writes),3)

    def test_disabled_alias_collision_stops_before_write(self):
        p = copy.deepcopy(next(iter(self.api.products.values())))
        p.update(id='9991',uid='9992',userId='300',enable=0,barcode='OTHER-SYNTH')
        p['productExtBarcodes']=[{'extBarcode':self.job['specifications'][0]['barcode']}]
        self.api.products[p['id']]=p
        with self.assertRaisesRegex(QueryError,'BARCODE_CONFLICT'): variants.execute_plan(self.api,self.plan,self.journal)
        self.assertFalse(self.api.writes)

    def test_concurrent_protected_field_change_stops_before_write(self):
        self.api.products['1001']['description']='Synthetic concurrent edit'
        with self.assertRaisesRegex(QueryError,'PROTECTED_PRODUCT_CHANGE'): variants.execute_plan(self.api,self.plan,self.journal)
        self.assertFalse(self.api.writes)

    def test_member_owner_and_group_membership_are_independently_checked(self):
        variants.execute_plan(self.api,self.plan,self.journal)
        action=self.plan['actions'][0]
        record=next(self.api.envelope(p) for p in self.api.products.values() if p['barcode']==action['newProducts'][0]['barcode'] and p['userId']=='100')
        record['product']['customerPrices'][0]['customerUserId']='200'
        with self.assertRaisesRegex(QueryError,'MEMBER_OWNER_MISMATCH'):variants.verify_created(self.plan,action,record)
        record['product']['customerPrices'][0]['customerUserId']='100';record['moreSpecProducts'].pop()
        with self.assertRaisesRegex(QueryError,'CREATED_GROUP_MISMATCH'):variants.verify_created(self.plan,action,record)

    def test_concurrent_membership_owner_change_stops_before_write(self):
        self.api.products['1001']['customerPrices'][0]['customerUserId']='200'
        with self.assertRaisesRegex(QueryError,'PROTECTED_PRODUCT_CHANGE'):variants.execute_plan(self.api,self.plan,self.journal)
        self.assertFalse(self.api.writes)

    def test_tampered_stock_payload_rejected(self):
        self.plan['actions'][0]['products'][1]['stock']=12
        with self.assertRaisesRegex(QueryError,'PLAN_CHANGED'): variants.execute_plan(self.api,self.plan,self.journal)
        self.assertFalse(self.api.writes)

    def test_group_coverage_default_and_metadata_failures(self):
        for mutation in ('coverage','default','conversion','source','tier','stock'):
            job=copy.deepcopy(self.job)
            if mutation=='coverage':job['sources'].pop()
            elif mutation=='default':job['sources'][0]['product']['attribute7']='0'
            elif mutation=='conversion':job['sources'][0]['caseproductItems']=[{'synthetic':True}]
            elif mutation=='source':job['specifications'][0]['sourceUid']='999'
            elif mutation=='tier':job['specifications'][0]['memberPrices'][0]['categoryUid']='999'
            else:job['specifications'][0]['stock']=12
            with self.subTest(mutation=mutation), self.assertRaises(QueryError):variants.prepare_plan(job)

    def test_corrupt_category_mapping_is_detected_in_independent_readback(self):
        self.api.corrupt_member_binding=True
        with self.assertRaises(QueryError):variants.execute_plan(self.api,self.plan,self.journal)
        self.assertEqual(len(self.api.writes),1)
        self.assertEqual(json.loads(self.journal.read_text())['stage'],'reconcile_required')


if __name__=='__main__': unittest.main()
