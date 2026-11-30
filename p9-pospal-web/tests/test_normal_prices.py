import copy
import html
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import normal_prices as n
from query_products import QueryError
FIXTURE = json.loads((ROOT / 'tests/normal-price-fixtures.json').read_text())


class Service:
    def __init__(self, **options):
        self.products = copy.deepcopy(FIXTURE['before']); self.options = options
        self.calls = []; self.rules = {}; self.summary_calls = {}; self.next_rule = 900
        for index in range(options.get('extra', 0)):
            product = copy.deepcopy(FIXTURE['before'][2]); product.update(id=str(1000+index), uid=str(900000000000001000+index))
            product['customerPrices'] = []; self.products.append(product)

    def confirm_store(self): self.calls.append('confirm')

    def post(self, route, form):
        self.calls.append(route)
        if route.endswith('LoadSubStoresWithGradeDDLJson'):
            return {'successed': True, 'stores': [{'id': 100}, {'id': 101}, {'id': 102}]}
        if route.endswith('LoadProductSummary') or route.endswith('LoadProductsByPage'):
            values = [p for p in self.products if str(p['userId']) == form['userId'] and p['enable'] == form['enable']]
            if route.endswith('LoadProductSummary'):
                key = (form['userId'],form['enable']);self.summary_calls[key] = self.summary_calls.get(key,0)+1
                return {'successed': True, 'totalRecord': len(values) + (1 if self.options.get('counts_changed') and self.summary_calls[key] > 1 else 0)}
            page = 1 if self.options.get('repeated_page') else form['pageIndex']
            values = values[(page-1)*100:page*100]
            return {'successed': True, 'contentView': ''.join('<tr data="'+p['id']+'" data-uid="'+p['uid']+'"></tr>' for p in values)}
        if route.endswith('QueryProductForPriceSchedule'):
            if self.options.get('permission_denied'): raise QueryError('ACCESS_OR_SESSION')
            if self.options.get('oversized'): raise QueryError('RESPONSE_TOO_LARGE')
            values = [p for p in self.products if str(p['userId']) == form['userId'] and p['enable'] == 1]
            if self.options.get('partial_native'): values = values[:1]
            rows = []
            for p in values:
                row = {'uid':p['uid'],'productName':p['name'],'productBarcode':p['barcode'],'stock':p['stock'],'buyPrice':p['buyPrice'],
                    'productSellPrice':p['sellPrice'],'sellPrice2':p.get('sellPrice2'),'productCustomerPrice':p['customerPrice'],
                    'IsCustomerDiscount':p['isCustomerDiscount'],'productCustomerPrices':[{'customerCategoryTxtUid':t['categoryUid'],
                    'customerCategoryUid':t['categoryUid'],'customerUserId':0,'price':t['price']} for t in p['customerPrices'] if t['customerUid']=='0']}
                rows.append('<tr rowJson="'+html.escape(json.dumps(row,ensure_ascii=False),quote=True)+'"></tr>')
            return {'successed':True,'productNum':len(values),'view':''.join(rows)}
        if route.endswith('FindProduct'):
            product = copy.deepcopy(next(p for p in self.products if p['id'] == form['productId']))
            if self.options.get('wrong_store'):product['userId']=999
            return {'successed':True,'product':product}
        if route.endswith('LoadProductPriceScheduleList'):
            return {'successed':True,'view':' '.join(r['remark'] for r in self.rules.values())}
        if route.endswith('SaveProductPriceSchedule'):
            fields = urllib.parse.parse_qs(urllib.parse.urlencode(form));items = json.loads(fields['productDiscounts'][0]);self.next_rule+=1;rule_id=str(self.next_rule)
            self.rules[rule_id]={'id':rule_id,'userId':fields['rule[userId]'][0],
                'assignUserIds':fields['rule[assignUserIds][]'],'executionType':0,'state':0,'syncPriceLabel':0,
                'remark':fields['rule[remark]'][0],'orderNumber':'SYNTHETIC-'+rule_id,
                'products':[{'productTxtUid':i['productUid'],'presetPrice':float(i['presetPrice']),
                    'productCustomerPrices':[{'customerCategoryTxtUid':t['customerCategoryUid'],'price':float(t['price'])} for t in i['productCustomerPrices']]} for i in items]}
            if self.options.get('rule_scope'): self.rules[rule_id]['assignUserIds']=['999']
            if self.options.get('save_timeout'): raise QueryError('TRANSPORT_OR_RESPONSE')
            return {'successed':True,'ruleId':rule_id,'execNow':False}
        if route.endswith('FindProductPriceSchedule'):
            return {'successed':True,'rule':copy.deepcopy(self.rules[form['ruleId']])}
        if route.endswith('BatchProductPriceSchedule'):
            if self.options.get('execute_before_timeout'):raise QueryError('TRANSPORT_OR_RESPONSE')
            rule = self.rules[form['id']];rule['state']=1
            for wanted in rule['products']:
                for p in self.products:
                    if p['uid']!=wanted['productTxtUid'] or str(p['userId']) not in rule['assignUserIds']:continue
                    for tier in wanted['productCustomerPrices']:
                        existing = next((t for t in p['customerPrices'] if t['categoryUid']==tier['customerCategoryTxtUid'] and t['customerUid']=='0'),None)
                        if existing:existing['price']=tier['price']
                        else:
                            c=tier['customerCategoryTxtUid'];p['customerPrices'].append({'id':'990'+p['id'],'uid':'6000000000000099'+p['id'],
                                'userId':p['userId'],'productUid':p['uid'],'customerUserId':int(FIXTURE['scope']['normalCategory']['ownerUserId']),'categoryUid':c,'categoryTxtUid':c,
                                'customerUid':'0','customerTxtUid':'0','price':tier['price'],'salable':1})
                    p['updatedDatetime']='after'
                    if self.options.get('side_effect'):p['stock']+=1
            if self.options.get('execute_timeout'):raise QueryError('TRANSPORT_OR_RESPONSE')
            return {'successed':True}
        raise AssertionError('Unexpected synthetic route')


def prepare(service=None):
    service = service or Service()
    snapshot = n.scan_catalogue(service,FIXTURE['scope'])
    return snapshot,n.prepare_plan(snapshot,FIXTURE['operationKey'],FIXTURE['executionTime'],2)


def execute_case(options):
    service=Service(**options)
    snapshot,plan=prepare(service)
    with tempfile.TemporaryDirectory() as directory:
        def execute():
            try:return n.execute_plan(service,plan,directory)
            except QueryError as e:return {'error':e.code}
        first=execute();second=execute()
        writes=[c for c in service.calls if c.endswith('SaveProductPriceSchedule') or c.endswith('BatchProductPriceSchedule')]
        return {'first':first,'second':second,'writes':writes}


class NormalPricesTests(unittest.TestCase):
    def test_complete_scopes_and_per_product_amounts(self):
        snapshot,plan=prepare()
        self.assertEqual(len(snapshot['records']),8)
        self.assertEqual(len(plan['changes']),4)
        self.assertEqual({c['reason'] for c in plan['changes']},{'explicit','fallback'})
        self.assertEqual([b['scope']['assignUserIds'] for b in plan['batches']],[['101'],['101'],['102']])
        self.assertEqual(plan['batches'][0]['productDiscounts'][0]['sellPrice2'],'')
        self.assertEqual(plan['batches'][0]['productDiscounts'][0]['oldStock'],'0.25')
        self.assertEqual(plan['batches'][0]['productDiscounts'][1]['presetPrice'],'0.00')
        self.assertEqual(n.validate_snapshot(snapshot)[0]['storeIds'],['101','102'])

    def test_full_paging_and_native_fallback(self):
        snapshot,_=prepare(Service(extra=101))
        self.assertEqual(len(snapshot['records']),109)
        self.assertEqual(snapshot['coverage'][0]['pages'],2)
        for option in ('partial_native','oversized'):
            snapshot,plan=prepare(Service(**{option:True}))
            self.assertEqual(len(plan['changes']),4)
            self.assertEqual(snapshot['coverage'][0]['source'],'details')

    def test_changed_pages_identity_and_denied_access_stop(self):
        for options,code in [({'counts_changed':True},'CATALOGUE_CHANGED'),({'wrong_store':True},'PRODUCT_IDENTITY'),
                             ({'permission_denied':True},'ACCESS_OR_SESSION'),({'extra':101,'repeated_page':True},'INCOMPLETE_COVERAGE')]:
            with self.subTest(options=options):
                with self.assertRaises(QueryError) as raised:prepare(Service(**options))
                self.assertEqual(raised.exception.code,code)

    def test_inputs_and_plan_tampering_cannot_write(self):
        snapshot,plan=prepare()
        wrong=copy.deepcopy(FIXTURE['scope']);wrong['normalCategory']['discount']='80'
        with self.assertRaises(QueryError):n.scope_input(wrong)
        wrong=copy.deepcopy(snapshot);wrong['coverage'][0]['total']+=1
        with self.assertRaises(QueryError):n.prepare_plan(wrong,'synthetic-task','2001-01-01 00:00:00')
        service=Service();plan['batches'][0]['productDiscounts'][0]['presetPrice']='100'
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(QueryError) as error:n.execute_plan(service,plan,directory)
            self.assertEqual(error.exception.code,'PLAN_CHANGED')
            self.assertEqual(service.calls,[])

    def test_success_and_existing_journal_are_once_only(self):
        result=execute_case({})
        self.assertTrue(result['first']['verified']);self.assertTrue(result['second']['readOnlyRecovery'])
        self.assertEqual(result['first']['remainingDifferences'],0)
        self.assertEqual(len(result['writes']),6)
        self.assertEqual(sum(b['normalTiersInserted'] for b in result['first']['batches']),1)

    def test_uncertain_save_execute_and_side_effects(self):
        for options,error,writes in [({'save_timeout':True},'TRANSPORT_OR_RESPONSE',1),
                ({'execute_before_timeout':True},'BATCH_RECONCILE_REQUIRED',2),({'side_effect':True},'BATCH_RECONCILE_REQUIRED',2),
                ({'rule_scope':True},'RULE_STORE_SCOPE',1)]:
            result=execute_case(options);self.assertEqual(result['first']['error'],error);self.assertEqual(len(result['writes']),writes)
        self.assertTrue(execute_case({'execute_timeout':True})['first']['verified'])

    def test_fields_flags_blocked_prices_and_timing_are_protected(self):
        service=Service();snapshot,plan=prepare(service)
        with tempfile.TemporaryDirectory() as directory:n.execute_plan(service,plan,directory)
        before=[p for p in FIXTURE['before'] if p['id'] in {r['id'] for r in plan['changes']}]
        after=[p for p in service.products if p['id'] in {r['id'] for r in plan['changes']}]
        category=FIXTURE['scope']['normalCategory']['uid']
        for field in ('stock','buyPrice','enable','isCustomerDiscount','customerPrice'):
            changed=copy.deepcopy(after);changed[0][field]=999
            self.assertFalse(n.verify_products(before,changed,category,FIXTURE['scope']['normalCategory']['ownerUserId'])['verified'])
        changed=copy.deepcopy(after);changed[1]['customerPrices'][0]['salable']=1
        self.assertFalse(n.verify_products(before,changed,category,FIXTURE['scope']['normalCategory']['ownerUserId'])['verified'])
        changed=copy.deepcopy(after);changed[0]['ProductTimingRuleList'][0]['excessAmount']=999
        self.assertFalse(n.verify_products(before,changed,category,FIXTURE['scope']['normalCategory']['ownerUserId'])['verified'])

    def test_offline_cli_and_package_output_boundary(self):
        snapshot,plan=prepare()
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'snapshot.json';source.write_text(json.dumps(snapshot))
            command=[sys.executable,'-B',str(ROOT/'scripts/normal_prices.py')]
            result=subprocess.run(command+['plan','--snapshot',str(source),'--operation-key',FIXTURE['operationKey'],'--execution-time',FIXTURE['executionTime'],'--batch-size','2'],capture_output=True,text=True)
            self.assertEqual(result.returncode,0);self.assertEqual(json.loads(result.stdout),plan)
            invalid=subprocess.run(command+['--unexpected=private-marker'],capture_output=True,text=True)
            self.assertEqual(invalid.returncode,1);self.assertNotIn('private-marker',invalid.stderr+invalid.stdout)
            with self.assertRaises(QueryError):n.private_write(ROOT/'private-test-forbidden.json',snapshot)
            self.assertFalse((ROOT/'private-test-forbidden.json').exists())

    def test_category_owner_is_distinct_from_affected_store(self):
        snapshot,plan=prepare()
        wrong=copy.deepcopy(snapshot);wrong['scope']['normalCategory']['ownerUserId']='999'
        with self.assertRaises(QueryError) as raised:n.prepare_plan(wrong,FIXTURE['operationKey'],FIXTURE['executionTime'])
        self.assertEqual(raised.exception.code,'NORMAL_CATEGORY_OWNER')
        for key,time in [(None,FIXTURE['executionTime']),(FIXTURE['operationKey'],'2001-02-31 12:00:00')]:
            with self.assertRaises(QueryError):n.prepare_plan(snapshot,key,time)
        service=Service();service.products[4]['customerPrice']=None
        with self.assertRaises(QueryError) as raised:prepare(service)
        self.assertEqual(raised.exception.code,'MISSING_MEMBER_FALLBACK')
        with self.assertRaises(QueryError):n.execute_plan(Service(),plan,ROOT/'forbidden-normal-journal')
        self.assertFalse((ROOT/'forbidden-normal-journal').exists())

    def test_new_journal_cannot_repeat_a_pending_operation_and_noop_does_not_write(self):
        service=Service(save_timeout=True);snapshot,plan=prepare(service)
        with tempfile.TemporaryDirectory() as first,tempfile.TemporaryDirectory() as second:
            with self.assertRaises(QueryError):n.execute_plan(service,plan,first)
            with self.assertRaises(QueryError) as raised:n.execute_plan(service,plan,second)
            self.assertEqual(raised.exception.code,'EXISTING_OPERATION')
            self.assertEqual(service.calls.count('/Product/SaveProductPriceSchedule'),1)
        service=Service();snapshot,plan=prepare(service)
        with tempfile.TemporaryDirectory() as directory:n.execute_plan(service,plan,directory)
        snapshot=n.scan_catalogue(service,FIXTURE['scope']);plan=n.prepare_plan(snapshot,'synthetic-noop-task',FIXTURE['executionTime'])
        service.calls=[]
        with tempfile.TemporaryDirectory() as directory:self.assertTrue(n.execute_plan(service,plan,directory)['verified'])
        self.assertFalse(any(c.endswith('SaveProductPriceSchedule') or c.endswith('BatchProductPriceSchedule') for c in service.calls))


def parity():
    snapshot,plan=prepare()
    return {'snapshot':snapshot,'plan':plan,'forms':[urllib.parse.parse_qs(n.save_form(b)) for b in plan['batches']],
        'executions':{key:execute_case(options) for key,options in {'normal':{},'save_timeout':{'save_timeout':True},
        'execute_timeout':{'execute_timeout':True},'execute_before_timeout':{'execute_before_timeout':True},
        'side_effect':{'side_effect':True},'rule_scope':{'rule_scope':True}}.items()}}


if __name__=='__main__':
    if sys.argv[1:]==['--parity-json']:print(json.dumps(parity(),ensure_ascii=False))
    else:unittest.main()
