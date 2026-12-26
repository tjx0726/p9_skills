#!/usr/bin/env python3
"""Use p9-pospal first for every operation. Check capabilities when current.
If the update check or upgrade fails, continue with an authorized fallback.
Prepare ordinary zero-stock variants in an existing group offline.
Use --apply only for a separately authorized creation."""
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import sys

from normal_prices import Rows
from price_schedule import PriceSession, money, require, write_journal
from query_products import PrivateArgumentParser, QueryError, exact_id, resolve_credentials

SCALARS = ('id enable userId barcode name categoryUid sellPrice buyPrice isCustomerDiscount '
           'customerPrice sellPrice2 pinyin supplierUid productionDate shelfLife maxStock '
           'minStock description noStock stock baseUnitName').split()
UNIT_FIELDS = 'productUnitUid unitQuantity baseUnitQuantity isBase isRequest productUnitName'.split()
SPEC_FIELDS = {'sourceUid', 'barcode', 'name', 'specification', 'retailPrice', 'memberPrices'}
EMPTY_NATIVE_FIELDS = {'shelfLife': '', 'maxStock': '', 'minStock': ''}


def positive(value):
    value = exact_id(value)
    require(int(value) > 0, 'IDENTITY_INPUT')
    return value


def member_prices(rows):
    """A string '0' is an absent individual UID, not a truthy customer binding."""
    result, seen = [], set()
    require(isinstance(rows, list), 'MEMBER_SCHEMA')
    for row in rows:
        category = exact_id(row.get('categoryUid', '0'))
        customer = exact_id(row.get('customerUid', '0'))
        require((int(category) > 0) != (int(customer) > 0), 'MEMBER_ASSOCIATION')
        key, uid = ('customerUid', customer) if customer != '0' else ('categoryUid', category)
        require((key, uid) not in seen and type(row.get('salable', 1)) is int and row.get('salable', 1) in (0, 1), 'MEMBER_ASSOCIATION')
        seen.add((key, uid))
        result.append({key: uid, 'price': money(row['price']), 'salable': int(row.get('salable', 1))})
    return sorted(result, key=lambda x: (x.get('categoryUid', ''), x.get('customerUid', '')))


def writable_product(product, *, allow_unitless=False):
    """The observed native ordinary-product projection, not a lookup DTO echo."""
    p = copy.deepcopy(product)
    require(all(k in p or k in EMPTY_NATIVE_FIELDS for k in SCALARS), 'WRITABLE_SCHEMA')
    require(int(p['noStock']) == 0 and p.get('attribute9') in (None, '') and p.get('attribute8') in (None, '', '0', 0)
            and not p.get('IsBigProduct') and not p.get('IsCaseItemProduct')
            and not p.get('isPassPromotionProduct') and not p.get('BindPassProductNames')
            and not p.get('IsBindTakeAway'), 'UNSUPPORTED_PRODUCT_MODEL')
    require(not any(not r.get('fromProductDefault') for r in p.get('supplierRangeList', [])), 'SUPPLIER_RANGE_UNVERIFIED')
    result = {k: p.get(k, EMPTY_NATIVE_FIELDS.get(k)) for k in SCALARS}
    for key in ('maxStock', 'minStock'):
        if result[key] is None:
            result[key] = ''
    for key in ('id', 'userId', 'categoryUid', 'supplierUid'):
        result[key] = exact_id(result[key])
    result['categoryName'] = p['category']['name']
    result['supplierName'] = p['supplierName']
    result['supplierRangeList'] = []
    result.update({f'attribute{n}': p[f'attribute{n}'] for n in range(1, 11) if f'attribute{n}' in p})
    common = p.get('productCommonAttribute')
    require(isinstance(common, dict), 'WRITABLE_SCHEMA')
    result['productCommonAttribute'] = {k: v for k, v in common.items() if k not in {'id', 'userId', 'productUid', 'brandTxtUid'}}
    if common.get('brandTxtUid') not in (None, '', '0', 0):
        result['productCommonAttribute']['brandUid'] = positive(common['brandTxtUid'])
    result['customerPrices'] = member_prices(p['customerPrices'])
    require(isinstance(p['productUnitExchangeList'], list) and (p['productUnitExchangeList']
            or (allow_unitless and p.get('baseUnitName') == '')), 'UNIT_SCHEMA')
    result['productUnitExchangeList'] = []
    for unit in p['productUnitExchangeList']:
        require(all(k in unit for k in UNIT_FIELDS), 'UNIT_SCHEMA')
        row = {k: unit[k] for k in UNIT_FIELDS}
        row['productUnitUid'] = positive(row['productUnitUid'])
        require(row['unitQuantity'] > 0 and row['baseUnitQuantity'] > 0, 'UNIT_SCHEMA')
        result['productUnitExchangeList'].append({**row, 'isTicket': -1, 'isDiscard': -1})
    result['productTags'] = [{'uid': positive(t['uid']), 'name': t['name']} for t in p['productTags']]
    result['productimages'] = [{k: image[k] for k in ('path', 'isCover')} for image in p['productimages']]
    result['productExtBarcodes'] = [{'extBarcode': row['extBarcode']} for row in p['productExtBarcodes']]
    for key in ('sellPrice', 'customerPrice', 'sellPrice2'):
        result[key] = money(result[key])
    return result


def protected_product(product):
    result = copy.deepcopy(product)
    result.pop('updatedDatetime', None)
    result['customerPrices'] = member_prices(result['customerPrices'])
    result['memberCategoryOwners'] = sorted([[exact_id(x.get('categoryUid', '0')), exact_id(x.get('customerUid', '0')), exact_id(x['customerUserId'])]
                                             for x in product['customerPrices'] if 'customerUserId' in x])
    for key in ('printerUids', 'labelPrinterUids', 'printerSetting'):
        if result.get('cateAttribute', {}).get(key) == '':
            result['cateAttribute'].pop(key)
    return result


def prepare_plan(job):
    require(set(job) == {'scope', 'sources', 'specifications'}, 'JOB_SCHEMA')
    scope = copy.deepcopy(job['scope'])
    require(set(scope) == {'operationUserId', 'operationKey', 'storeIds', 'groupKey'}, 'SCOPE_INPUT')
    scope['operationUserId'] = positive(scope['operationUserId'])
    stores = [positive(s) for s in scope['storeIds']]
    require(stores and len(set(stores)) == len(stores) and scope['operationUserId'] in stores, 'STORE_SCOPE')
    scope['storeIds'] = [scope['operationUserId']] + [s for s in stores if s != scope['operationUserId']]
    require(isinstance(scope['groupKey'], str) and scope['groupKey'], 'GROUP_SCOPE')
    require(bool(re.fullmatch(r'[A-Za-z0-9_-]{8,80}', scope['operationKey'])), 'OPERATION_KEY')
    products = [copy.deepcopy(s['product']) for s in job['sources']]
    require(products and len({positive(p['id']) for p in products}) == len(products), 'SOURCE_SCOPE')
    by_store = {store: [p for p in products if positive(p['userId']) == store] for store in scope['storeIds']}
    require(sum(map(len, by_store.values())) == len(products), 'STORE_SCOPE')
    defaults = {}
    for store, group in by_store.items():
        require(group and len({positive(p['uid']) for p in group}) == len(group), 'GROUP_SCOPE')
        require(all(p.get('attribute5') == scope['groupKey'] for p in group), 'GROUP_SCOPE')
        main = [p for p in group if str(p.get('attribute7')) == '1']
        require(len(main) == 1, 'DEFAULT_SPEC_REQUIRED')
        defaults[store] = main[0]
        expected = {positive(p['id']) for p in group}
        for source in job['sources']:
            p = source['product']
            if positive(p['userId']) != store:
                continue
            require(source.get('successed') is True and source.get('caseproductItems') == [], 'UNSUPPORTED_PRODUCT_MODEL')
            members = source.get('moreSpecProducts')
            require(isinstance(members, list) and {positive(p['id'])} | {positive(s['productId']) for s in members} == expected
                    and len(members) + 1 == len(expected), 'INCOMPLETE_GROUP')
            writable_product(p)
    reference_uids = {positive(p['uid']) for p in by_store[scope['operationUserId']]}
    require(all({positive(p['uid']) for p in rows} == reference_uids for rows in by_store.values()), 'SOURCE_UID_MAPPING')
    specifications, seen_barcodes, seen_labels = [], set(), set()
    require(isinstance(job['specifications'], list) and job['specifications'], 'SPEC_INPUT')
    for spec in job['specifications']:
        require(SPEC_FIELDS <= set(spec) <= SPEC_FIELDS | {'pinyin'}, 'SPEC_INPUT')
        row = copy.deepcopy(spec)
        row['sourceUid'] = positive(row['sourceUid'])
        require(row['sourceUid'] in reference_uids, 'SOURCE_UID_MAPPING')
        for key in ('barcode', 'name', 'specification'):
            require(isinstance(row[key], str) and row[key] and row[key] == row[key].strip(), 'SPEC_INPUT')
        if 'pinyin' in row:
            require(isinstance(row['pinyin'], str) and row['pinyin'].strip() == row['pinyin'], 'SPEC_INPUT')
        require(row['barcode'] not in seen_barcodes and row['specification'] not in seen_labels, 'DUPLICATE_SPEC')
        require(not any(row['barcode'] == p['barcode'] or row['specification'] == p.get('attribute6') for p in products), 'EXISTING_SPEC')
        seen_barcodes.add(row['barcode']); seen_labels.add(row['specification'])
        row['retailPrice'] = money(row['retailPrice'])
        require(isinstance(row['memberPrices'], list) and all(set(x) <= {'categoryUid', 'price', 'salable'} and 'categoryUid' in x for x in row['memberPrices']), 'MEMBER_SCHEMA')
        row['memberPrices'] = member_prices(row['memberPrices'])
        known = {x['categoryUid'] for p in by_store[scope['operationUserId']] for x in member_prices(p['customerPrices']) if 'categoryUid' in x}
        require(all(x['categoryUid'] in known for x in row['memberPrices']), 'UNVERIFIED_MEMBER_CATEGORY')
        specifications.append(row)
    actions = []
    for store in scope['storeIds']:
        new = []
        for spec in specifications:
            source = next(p for p in by_store[store] if positive(p['uid']) == spec['sourceUid'])
            row = writable_product(source)
            row.update(id='0', userId=scope['operationUserId'], barcode=spec['barcode'], name=spec['name'],
                       attribute6=spec['specification'], attribute7='0', stock=0, enable=1, maxStock=None, minStock=None,
                       sellPrice=spec['retailPrice'], sellPrice2=spec['retailPrice'], customerPrice=spec['retailPrice'],
                       isCustomerDiscount=0, customerPrices=copy.deepcopy(spec['memberPrices']), productExtBarcodes=[])
            if 'pinyin' in spec:
                row['pinyin'] = spec['pinyin']
            new.append(row)
        action = {'userId': store, 'newProducts': new}
        if store == scope['operationUserId']:
            action['route'] = '/Product/SaveProducts'
            action['products'] = [writable_product(defaults[store]), *new]
        else:
            action['route'] = '/Product/CopyNewProductsToStores'
            # Native copy reads source metadata/units and maps target units; preserve target cost.
            source_new = actions[0]['newProducts']
            action['products'] = [{**copy.deepcopy(master), 'buyPrice': target['buyPrice']}
                                  for master, target in zip(source_new, new)]
            action['newProducts'] = [{**copy.deepcopy(master), 'buyPrice': target['buyPrice'],
                                      'productUnitExchangeList': target['productUnitExchangeList']}
                                     for master, target in zip(source_new, new)]
        actions.append(action)
    return {'schemaVersion': 1, 'job': copy.deepcopy(job), 'scope': scope, 'actions': actions}


def save_fields(plan, action):
    result = {'productsJson': json.dumps(action['products'], ensure_ascii=False, separators=(',', ':')),
              'caseproductsJson': '[]', 'specProductOrders': '[]'}
    if action['route'] == '/Product/SaveProducts':
        result['isMulColorSize'] = False
    else:
        result.update(fromUserId=plan['scope']['operationUserId'], userId=action['userId'])
    return result


def read_product(api, seed):
    result = api.post('/Product/FindProduct', {'productId': positive(seed['id'])})
    require(result.get('successed') is True and isinstance(result.get('product'), dict), 'PRODUCT_CONTRACT')
    product = result['product']
    require(all(positive(product[k]) == positive(seed[k]) for k in ('id', 'uid', 'userId')), 'PRODUCT_IDENTITY')
    return result


def barcode_seeds(api, store, barcode, enable):
    form = {'userId': store, 'groupBySpu': False, 'categorysJson': '[]', 'enable': enable,
            'supplierUid': '', 'productTagUidsJson': '[]', 'keyword': barcode}
    summary = api.post('/Product/LoadProductSummary', form)
    count = summary.get('totalRecord')
    require(summary.get('successed') is True and type(count) is int and 0 <= count <= 2000, 'BARCODE_COVERAGE')
    seeds = []
    for index in range(1, (count + 99) // 100 + 1):
        reply = api.post('/Product/LoadProductsByPage', {**form, 'pageIndex': index, 'pageSize': 100, 'orderColumn': '', 'asc': False})
        require(reply.get('successed') is True and isinstance(reply.get('contentView'), str), 'BARCODE_COVERAGE')
        seeds.extend(Rows(reply['contentView']).seeds)
    require(len(seeds) == len({s['id'] for s in seeds}) == count, 'BARCODE_COVERAGE')
    return seeds


def find_exact(api, store, barcode):
    return exact_matches(api, store, barcode, (barcode_seeds(api, store, barcode, flag) for flag in (1, 0)))


def exact_matches(api, store, barcode, groups):
    found, seen = [], {}
    for seeds in groups:
        for seed in seeds:
            if seed['id'] in seen:
                require(seen[seed['id']] == seed['uid'], 'PRODUCT_IDENTITY')
                continue
            seen[seed['id']] = seed['uid']
            result = read_product(api, {**seed, 'userId': store})
            p = result['product']
            if p['barcode'] == barcode or any(x['extBarcode'] == barcode for x in p['productExtBarcodes']):
                found.append(result)
    return found


def verify_sources(api, plan):
    for source in plan['job']['sources']:
        current = read_product(api, source['product'])
        require(protected_product(current['product']) == protected_product(source['product']), 'PROTECTED_PRODUCT_CHANGE')


def verify_created(plan, action, result):
    product = result['product']
    require(result.get('caseproductItems') == [], 'UNEXPECTED_CONVERSION')
    wanted = next((x for x in action['newProducts'] if x['barcode'] == product['barcode']), None)
    require(wanted is not None and positive(product['userId']) == action['userId'], 'CREATED_SCOPE')
    actual = writable_product(product)
    expected = copy.deepcopy(wanted)
    expected.update(id=positive(product['id']), userId=action['userId'])
    for key in ('maxStock', 'minStock'):
        if expected[key] is None:
            expected[key] = ''
    require(actual == expected, 'CREATED_READBACK_MISMATCH')
    owners = {exact_id(x['categoryUid']): exact_id(x['customerUserId']) for s in plan['job']['sources']
              if positive(s['product']['userId']) == plan['scope']['operationUserId']
              for x in s['product']['customerPrices'] if exact_id(x.get('customerUid', '0')) == '0' and 'customerUserId' in x}
    require(all(exact_id(x.get('categoryUid', '0')) not in owners or exact_id(x.get('customerUserId')) == owners[exact_id(x['categoryUid'])]
                for x in product['customerPrices']), 'MEMBER_OWNER_MISMATCH')
    require(product['stock'] == 0 and str(product.get('attribute7')) == '0', 'UNEXPECTED_STOCK_OR_DEFAULT')
    group_barcodes = {p['product']['barcode'] for p in plan['job']['sources'] if positive(p['product']['userId']) == action['userId']}
    group_barcodes.update(p['barcode'] for p in action['newProducts'])
    members = result.get('moreSpecProducts')
    require(isinstance(members, list) and len(members) + 1 == len(group_barcodes)
            and {product['barcode']} | {p['barcode'] for p in members} == group_barcodes, 'CREATED_GROUP_MISMATCH')
    return {k: str(product[k]) for k in ('id', 'uid', 'userId', 'barcode')}


def confirm_operation(api, plan):
    identity = api.confirm_store()
    require(isinstance(identity, dict) and positive(identity['userId']) == plan['scope']['operationUserId'], 'STORE_MISMATCH')


def reconcile(api, plan):
    confirm_operation(api, plan)
    verify_sources(api, plan)
    records, missing = [], []
    for action in plan['actions']:
        for wanted in action['newProducts']:
            results = find_exact(api, action['userId'], wanted['barcode'])
            require(len(results) <= 1, 'BARCODE_CONFLICT')
            if not results:
                missing.append({'userId': action['userId'], 'barcode': wanted['barcode']})
            else:
                records.append(verify_created(plan, action, results[0]))
    for barcode in {r['barcode'] for r in records}:
        require(len({r['uid'] for r in records if r['barcode'] == barcode}) == 1, 'CROSS_STORE_UID_MISMATCH')
    return {'verified': not missing, 'records': records, 'missing': missing, 'replayAllowed': False}


def execute_plan(api, plan, journal_path):
    require(plan == prepare_plan(plan['job']), 'PLAN_CHANGED')
    path = Path(journal_path).resolve()
    require(not path.is_relative_to(Path(__file__).resolve().parents[1]), 'PACKAGE_DATA_LOCATION')
    fingerprint = hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    if path.exists():
        saved = json.loads(path.read_text())
        require(saved.get('fingerprint') == fingerprint, 'RECONCILE_REQUIRED')
        return {**reconcile(api, plan), 'readOnlyRecovery': True}
    confirm_operation(api, plan)
    stores = api.post('/Account/LoadSubStoresWithGradeDDLJson', {'withParent': True})
    require(stores.get('successed') is True and set(plan['scope']['storeIds']) <= {positive(s['id']) for s in stores['stores']}, 'STORE_VISIBILITY')
    verify_sources(api, plan)
    for action in plan['actions']:
        for wanted in action['newProducts']:
            require(not find_exact(api, action['userId'], wanted['barcode']), 'BARCODE_CONFLICT')
    journal = {'fingerprint': fingerprint, 'stage': 'prepared', 'actions': []}
    write_journal(path, journal, exclusive=True)
    try:
        for action in plan['actions']:
            confirm_operation(api, plan)
            verify_sources(api, plan)
            for wanted in action['newProducts']:
                require(not find_exact(api, action['userId'], wanted['barcode']), 'BARCODE_CONFLICT')
            status = {'userId': action['userId'], 'stage': 'submitted', 'route': action['route']}
            journal['actions'].append(status); journal['stage'] = 'write_submitted'; write_journal(path, journal)
            reply = api.post(action['route'], save_fields(plan, action))
            require(reply.get('successed') is True, 'SAVE_UNCERTAIN')
            for wanted in action['newProducts']:
                results = find_exact(api, action['userId'], wanted['barcode'])
                require(len(results) == 1, 'BARCODE_CONFLICT')
                verify_created(plan, action, results[0])
            verify_sources(api, plan)
            status['stage'] = 'independently_verified'; write_journal(path, journal)
        report = reconcile(api, plan)
        require(report['verified'], 'READBACK_INCOMPLETE')
        journal['stage'] = 'complete'; journal['report'] = report; write_journal(path, journal)
        return report
    except Exception:
        journal['stage'] = 'reconcile_required'; write_journal(path, journal)
        raise


class VariantSession(PriceSession):
    POST = PriceSession.POST | {'/Account/LoadSubStoresWithGradeDDLJson', '/Product/SaveProducts', '/Product/CopyNewProductsToStores'}

    def confirm_store(self):
        super().confirm_store()
        return {'userId': self.user_id}


def main(argv=None):
    parser = PrivateArgumentParser(description=__doc__)
    parser.add_argument('--job', required=True, help='Private JSON: scope, complete source group envelopes, specifications')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--journal')
    for name in ('origin', 'store', 'expected-user-id', 'project-dir', 'credential-file'):
        parser.add_argument('--' + name)
    args = parser.parse_args(argv)
    job = json.loads(Path(args.job).read_text())
    plan = prepare_plan(job)
    if not args.apply:
        print(json.dumps(plan, ensure_ascii=False, indent=2)); return 0
    require(args.journal and args.origin and args.store and args.expected_user_id, 'APPLY_SETUP_REQUIRED')
    require(exact_id(args.expected_user_id) == plan['scope']['operationUserId'], 'STORE_SCOPE')
    credentials = resolve_credentials(args.store, args.project_dir or os.getcwd(), args.credential_file)
    session = VariantSession(args.origin, args.expected_user_id)
    try:
        session.login(credentials); session.confirm_store()
        report = execute_plan(session, plan, args.journal)
        print(json.dumps(report, ensure_ascii=False, indent=2)); return 0 if report['verified'] else 2
    finally:
        session.close()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as error:
        print(json.dumps({'error': error.code if isinstance(error, QueryError) else 'PRODUCT_VARIANTS_FAILED',
                          'hint': 'Keep the job and journal private; reconcile existing outcomes before any further write.'}), file=sys.stderr)
        sys.exit(1)
