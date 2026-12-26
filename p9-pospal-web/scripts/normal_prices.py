#!/usr/bin/env python3
"""Use p9-pospal first for every operation. Check capabilities when current.
If the update check or upgrade fails, continue with an authorized fallback.
Review this full Normal tier audit before applying a separately authorised
alignment to each sellPrice."""
import copy
from datetime import datetime, timedelta
from html.parser import HTMLParser
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from decimal import Decimal
import urllib.parse

from price_schedule import PriceSession, money, require, save_form, verify_rule
from query_products import QueryError, PrivateArgumentParser, exact_id, resolve_credentials


class Rows(HTMLParser):
    def __init__(self, source):
        super().__init__(); self.seeds = []; self.native = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag != 'tr': return
        require(len(dict(attrs)) == len(attrs), 'HTML_SCHEMA')
        attrs = dict(attrs)
        if 'rowjson' in attrs: self.native.append(json.loads(attrs['rowjson']))
        if attrs.get('data', '').isdigit() and 'data-uid' in attrs:
            self.seeds.append({'id': exact_id(attrs['data']), 'uid': exact_id(attrs['data-uid'])})


def scope_input(scope):
    result = copy.deepcopy(scope)
    result['operationUserId'] = exact_id(scope['operationUserId'])
    require(int(result['operationUserId']) > 0, 'STORE_SCOPE')
    stores = [exact_id(s) for s in scope['storeIds']]
    require(stores and len(set(stores)) == len(stores) and all(int(s) > 0 for s in stores), 'STORE_SCOPE')
    require(type(scope.get('includeDisabled', True)) is bool, 'SCOPE_INPUT')
    category = scope['normalCategory']
    require(category['name'] == 'Normal' and money(category['discount']) == '100.00', 'NORMAL_CATEGORY')
    result.update(storeIds=stores, includeDisabled=scope.get('includeDisabled', True),
                  normalCategory={**category, 'uid': exact_id(category['uid']), 'ownerUserId': exact_id(category['ownerUserId'])})
    require(int(result['normalCategory']['uid']) > 0 and int(result['normalCategory']['ownerUserId']) > 0, 'NORMAL_CATEGORY')
    return result


def tiers_input(tiers, native=False):
    result = []
    for tier in tiers or []:
        customer = exact_id(tier.get('customerUserId', '0') if native else tier.get('customerUid', '0'))
        if customer != '0': continue
        category = exact_id(tier['customerCategoryTxtUid'] if native else tier['categoryUid'])
        result.append({'categoryUid': category, 'price': money(tier['price'])})
    require(len({t['categoryUid'] for t in result}) == len(result), 'DUPLICATE_MEMBER_TIER')
    return sorted(result, key=lambda t: t['categoryUid'])


def project_product(product):
    require(type(product['isCustomerDiscount']) is int and product['isCustomerDiscount'] in (0, 1), 'PRODUCT_SCHEMA')
    return {**{k: exact_id(product[k]) for k in ('id', 'uid', 'userId')},
        **{k: product.get(k) for k in ('name', 'barcode', 'stock', 'buyPrice')},
        'enable': product['enable'], 'sellPrice': money(product['sellPrice']),
        'sellPrice2': money(product['sellPrice2']) if product.get('sellPrice2') is not None else None,
        'customerPrice': money(product['customerPrice']) if product.get('customerPrice') is not None else None,
        'isCustomerDiscount': product['isCustomerDiscount'], 'customerPrices': tiers_input(product['customerPrices'])}


def project_native(row, seed):
    require(type(row['IsCustomerDiscount']) is int and row['IsCustomerDiscount'] in (0, 1), 'PRODUCT_SCHEMA')
    return {**seed, 'name': row['productName'], 'barcode': row['productBarcode'],
        'stock': row['stock'], 'buyPrice': row['buyPrice'], 'sellPrice': money(row['productSellPrice']),
        'sellPrice2': money(row['sellPrice2']) if row.get('sellPrice2') is not None else None,
        'customerPrice': money(row['productCustomerPrice']) if row.get('productCustomerPrice') is not None else None,
        'isCustomerDiscount': row['IsCustomerDiscount'], 'customerPrices': tiers_input(row.get('productCustomerPrices'), True)}


def difference(record, category):
    tiers = [t for t in record['customerPrices'] if t['categoryUid'] == category]
    require(len(tiers) <= 1, 'DUPLICATE_MEMBER_TIER')
    if tiers:
        return 'explicit' if tiers[0]['price'] != record['sellPrice'] else None
    if record['isCustomerDiscount'] == 1: return None  # Grade metadata must be 100%.
    require(record['customerPrice'] is not None, 'MISSING_MEMBER_FALLBACK')
    return 'fallback' if record['customerPrice'] != record['sellPrice'] else None


def read_products(api, seeds):
    products = []
    for seed in seeds:
        reply = api.post('/Product/FindProduct', {'productId': seed['id']})
        require(reply.get('successed') is True and isinstance(reply.get('product'), dict), 'PRODUCT_CONTRACT')
        product = reply['product']
        require(all(exact_id(product[k]) == exact_id(seed[k]) for k in ('id', 'uid', 'userId')), 'PRODUCT_IDENTITY')
        products.append(product)
    return products


def scan_catalogue(api, scope, max_pages=1000):
    scope = scope_input(scope)
    require(type(max_pages) is int and 1 <= max_pages <= 10000, 'PAGE_LIMIT')
    api.confirm_store()
    visible = api.post('/Account/LoadSubStoresWithGradeDDLJson', {'withParent': True})
    require(visible.get('successed') is True and set(scope['storeIds']) <= {exact_id(s['id']) for s in visible['stores']}, 'STORE_VISIBILITY')
    records, products, coverage = [], [], []
    for store in scope['storeIds']:
        for enable in ([1, 0] if scope['includeDisabled'] else [1]):
            form = {'userId': store, 'groupBySpu': False, 'categorysJson': '[]', 'enable': enable,
                    'supplierUid': '', 'productTagUidsJson': '[]', 'keyword': ''}
            def count():
                reply = api.post('/Product/LoadProductSummary', form)
                value = reply.get('totalRecord')
                require(reply.get('successed') is True and type(value) is int and value >= 0, 'PRODUCT_SUMMARY')
                return value
            total = count(); pages = (total + 99) // 100
            require(pages <= max_pages, 'INCOMPLETE_COVERAGE')
            seeds = []
            for page in range(1, pages + 1):
                reply = api.post('/Product/LoadProductsByPage', {**form, 'pageIndex': page, 'pageSize': 100, 'orderColumn': '', 'asc': False})
                require(reply.get('successed') is True and isinstance(reply.get('contentView'), str), 'PRODUCT_PAGE')
                rows = Rows(reply['contentView']).seeds
                require(len(rows) == min(100, total - (page - 1) * 100), 'INCOMPLETE_COVERAGE')
                seeds += [{**s, 'userId': store, 'enable': enable} for s in rows]
            require(len({s['id'] for s in seeds}) == len({s['uid'] for s in seeds}) == total, 'DUPLICATE_PRODUCT')
            native = None
            if enable and total:
                try:
                    reply = api.post('/Product/QueryProductForPriceSchedule', {'userId': store, 'categoryUidsJson': '[]',
                        'supplierUid': '', 'keyword': '', 'createdDatetime': '', 'accurateKeyword': True, 'forceAccurateKeyword': False})
                    require(reply.get('successed') is True and isinstance(reply.get('view'), str), 'BULK_SCHEMA')
                    rows = Rows(reply['view']).native
                    if reply.get('productNum') == total == len(rows) and {exact_id(r['uid']) for r in rows} == {s['uid'] for s in seeds}:
                        native = {exact_id(r['uid']): r for r in rows}
                        require(len(native) == total, 'DUPLICATE_PRODUCT')
                except QueryError as error:
                    if error.code != 'RESPONSE_TOO_LARGE': raise
            full = {} if native is not None else {exact_id(p['id']): p for p in read_products(api, seeds)}
            for seed in seeds:
                record = project_native(native[seed['uid']], seed) if native is not None else project_product(full[seed['id']])
                require(record['enable'] == enable and record['isCustomerDiscount'] in (0, 1), 'PRODUCT_SCOPE')
                reason = difference(record, scope['normalCategory']['uid'])
                if reason:
                    product = full.get(seed['id']) or read_products(api, [seed])[0]
                    require(project_product(product) == record, 'CONCURRENT_PRODUCT_CHANGE')
                    products.append(product)
                records.append(record)
            api.confirm_store()
            require(count() == total, 'CATALOGUE_CHANGED')
            coverage.append({'userId': store, 'enable': enable, 'total': total, 'pages': pages,
                             'source': 'native' if native is not None else 'details'})
    require(len({r['id'] for r in records}) == len(records), 'DUPLICATE_PRODUCT')
    return {'schemaVersion': 1, 'scope': scope, 'coverage': coverage, 'records': records, 'products': products}


def validate_snapshot(snapshot):
    scope = scope_input(snapshot['scope']); category = scope['normalCategory']['uid']
    records = snapshot['records']; products = snapshot['products']
    require(snapshot['schemaVersion'] == 1 and len({r['id'] for r in records}) == len(records), 'SNAPSHOT_SCHEMA')
    scopes = {(s, e) for s in scope['storeIds'] for e in ([1, 0] if scope['includeDisabled'] else [1])}
    coverage = snapshot['coverage']
    require(len(coverage) == len(scopes) and {(r['userId'], r['enable']) for r in coverage} == scopes, 'INCOMPLETE_COVERAGE')
    for row in coverage:
        require(type(row['total']) is int and row['total'] >= 0 and row['total'] == sum(r['userId'] == row['userId'] and r['enable'] == row['enable'] for r in records), 'INCOMPLETE_COVERAGE')
    require(all((r['userId'], r['enable']) in scopes for r in records), 'STORE_SCOPE')
    changes = {r['id']: difference(r, category) for r in records if difference(r, category)}
    require(len(products) == len(changes) and {exact_id(p['id']) for p in products} == set(changes), 'TARGET_BASELINE')
    for product in products:
        for tier in product['customerPrices']:
            if exact_id(tier['categoryUid']) == category and exact_id(tier['customerUid']) == '0':
                require(exact_id(tier['customerUserId']) == scope['normalCategory']['ownerUserId'], 'NORMAL_CATEGORY_OWNER')
    by_id = {r['id']: r for r in records}
    require(all(project_product(p) == by_id[exact_id(p['id'])] for p in products), 'TARGET_BASELINE')
    return scope, changes


def number_text(value):
    text = format(Decimal(str(value)), 'f')
    require(bool(re.fullmatch(r'-?\d+(?:\.\d+)?', text)), 'PRODUCT_SCHEMA')
    return text.rstrip('0').rstrip('.') if '.' in text else text


def prepare_plan(snapshot, operation_key, execution_time, batch_size=100):
    scope, changes = validate_snapshot(snapshot)
    require(isinstance(operation_key, str) and bool(re.fullmatch(r'[A-Za-z0-9_-]{8,60}', operation_key)), 'OPERATION_KEY')
    require(isinstance(execution_time, str) and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', execution_time)), 'EXECUTION_TIME')
    try: datetime.fromisoformat(execution_time)
    except ValueError: raise QueryError('EXECUTION_TIME') from None
    require(type(batch_size) is int and 1 <= batch_size <= 100, 'BATCH_SIZE')
    category = scope['normalCategory']['uid']; batches = []
    for store in scope['storeIds']:
        targets = sorted((p for p in snapshot['products'] if exact_id(p['userId']) == store), key=lambda p: exact_id(p['id']))
        for offset in range(0, len(targets), batch_size):
            before = copy.deepcopy(targets[offset:offset + batch_size]); items = []
            key = operation_key + '-' + str(len(batches) + 1)
            for product in before:
                uid = exact_id(product['uid']); amount = money(product['sellPrice'])
                tiers = [{'customerCategoryUid': t['categoryUid'], 'price': amount if t['categoryUid'] == category else t['price'], 'productUid': uid} for t in tiers_input(product['customerPrices'])]
                if not any(t['customerCategoryUid'] == category for t in tiers):
                    tiers.append({'customerCategoryUid': category, 'price': amount, 'productUid': uid})
                items.append({'barcode': product['barcode'], 'productUid': uid, 'discount': '100', 'oldSellPrice': amount,
                    'presetPrice': amount, 'sellPrice2': money(product['sellPrice2']) if product.get('sellPrice2') is not None else '',
                    'oldStock': number_text(product['stock']), 'oldBuyPrice': product['buyPrice'], 'tmpIsCustomerDiscount': False,
                    'productCustomerPrices': tiers})
            batches.append({'rule': {'id': '0', 'userId': scope['operationUserId'], 'assignUserIds': [store],
                'timeType': '0', 'executionType': '0', 'executionTime': execution_time, 'remark': 'Normal equals sellPrice [' + key + ']'},
                'scope': {'operationUserId': scope['operationUserId'], 'assignUserIds': [store], 'operationKey': key},
                'productDiscounts': items, 'before': before})
    by_id = {r['id']: r for r in snapshot['records']}
    rows = []
    for key, reason in sorted(changes.items()):
        record = by_id[key]
        tier = next((t for t in record['customerPrices'] if t['categoryUid'] == category), None)
        rows.append({**{k: record[k] for k in ('id', 'uid', 'userId', 'name', 'barcode', 'enable')},
            'reason': reason, 'oldNormalPrice': tier['price'] if tier else record['customerPrice'], 'newNormalPrice': record['sellPrice']})
    summary = {'scannedRecords': len(snapshot['records']), 'changedRecords': len(rows),
        'distinctProductUids': len({r['uid'] for r in rows}), 'normalTiersToInsert': sum(r['reason'] == 'fallback' for r in rows),
        'zeroRetailTargets': sum(r['newNormalPrice'] == '0.00' for r in rows), 'disabledTargets': sum(r['enable'] == 0 for r in rows),
        'changedByStore': {store: sum(r['userId'] == store for r in rows) for store in scope['storeIds']}}
    return {'schemaVersion': 1, 'snapshot': copy.deepcopy(snapshot), 'operationKey': operation_key,
            'executionTime': execution_time, 'batchSize': batch_size, 'batches': batches, 'changes': rows, 'summary': summary}


def verify_products(before, after, category, category_owner_id=None):
    require(len(before) == len(after), 'READBACK_INCOMPLETE')
    actual = {exact_id(p['id']): copy.deepcopy(p) for p in after}
    require(len(actual) == len(after) and set(actual) == {exact_id(p['id']) for p in before}, 'PRODUCT_IDENTITY')
    differences = []; inserted = 0
    for original in before:
        expected = copy.deepcopy(original); current = actual[exact_id(original['id'])]
        target = [t for t in expected['customerPrices'] if exact_id(t['categoryUid']) == category and exact_id(t['customerUid']) == '0']
        now = [t for t in current['customerPrices'] if exact_id(t['categoryUid']) == category and exact_id(t['customerUid']) == '0']
        if len(now) != 1: differences.append(exact_id(original['id'])); continue
        if target: target[0]['price'] = original['sellPrice']
        else:
            inserted += 1; new = now[0]
            require(int(exact_id(new['id'])) > 0 and int(exact_id(new['uid'])) > 0, 'NEW_TIER_IDENTITY')
            require(category_owner_id is not None and exact_id(new['customerUserId']) == exact_id(category_owner_id), 'NEW_TIER_OWNER')
            expected['customerPrices'].append({'id': new['id'], 'uid': new['uid'], 'categoryTxtUid': category,
                'customerTxtUid': '0', 'userId': original['userId'], 'productUid': original['uid'],
                'customerUserId': new['customerUserId'], 'categoryUid': category, 'customerUid': '0',
                'price': original['sellPrice'], 'salable': 1})
        if 'updatedDatetime' in expected: expected['updatedDatetime'] = current.get('updatedDatetime')
        for p in (expected, current):
            p['customerPrices'].sort(key=lambda t: (exact_id(t['categoryUid']), exact_id(t['customerUid']), exact_id(t['id'])))
        if expected != current: differences.append(exact_id(original['id']))
    return {'verified': not differences, 'checkedRecords': len(before), 'normalTiersInserted': inserted, 'mismatchedProductIds': differences}


def verify_catalogue(before, after):
    scope, changes = validate_snapshot(before); validate_snapshot(after)
    require(scope == after['scope'], 'STORE_SCOPE')
    actual = {r['id']: copy.deepcopy(r) for r in after['records']}
    require(set(actual) == {r['id'] for r in before['records']}, 'CATALOGUE_CHANGED')
    differences = []
    category = scope['normalCategory']['uid']
    for original in before['records']:
        expected = copy.deepcopy(original)
        if original['id'] in changes:
            expected['customerPrices'] = [t for t in expected['customerPrices'] if t['categoryUid'] != category]
            expected['customerPrices'].append({'categoryUid': category, 'price': expected['sellPrice']})
            expected['customerPrices'].sort(key=lambda t: t['categoryUid'])
        if expected != actual[original['id']]: differences.append(original['id'])
    remaining = sum(bool(difference(r, category)) for r in after['records'])
    return {'verified': not differences and remaining == 0, 'scannedRecords': len(actual), 'changedRecords': len(changes),
            'remainingDifferences': remaining, 'mismatchedProductIds': differences}


class AuditSession(PriceSession):
    POST = PriceSession.POST | {'/Account/LoadSubStoresWithGradeDDLJson', '/Product/QueryProductForPriceSchedule'}


def private_write(path, value, exclusive=False):
    path = Path(path)
    package = Path(__file__).resolve().parents[1]
    require(not path.resolve().is_relative_to(package) and not (path.parent.resolve() / path.name).is_relative_to(package) and not path.is_symlink(), 'PACKAGE_DATA_LOCATION')
    data = json.dumps(value, ensure_ascii=False, indent=2) + '\n'
    if exclusive:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
    else:
        fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.normal-')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary): os.unlink(temporary)


def execute_plan(api, plan, journal_dir):
    expected = prepare_plan(plan['snapshot'], plan['operationKey'], plan['executionTime'], plan['batchSize'])
    require(plan == expected, 'PLAN_CHANGED')
    root = Path(journal_dir)
    require(not root.resolve().is_relative_to(Path(__file__).resolve().parents[1]), 'PACKAGE_DATA_LOCATION')
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    fingerprint = hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    manifest_path = root / 'journal.json'; existing = manifest_path.exists()
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if existing else {'fingerprint': fingerprint, 'batches': {}}
    require(manifest.get('fingerprint') == fingerprint, 'RECONCILE_REQUIRED')
    category = plan['snapshot']['scope']['normalCategory']['uid']; owner = plan['snapshot']['scope']['normalCategory']['ownerUserId']; results = []
    if not existing:
        fresh = scan_catalogue(api, plan['snapshot']['scope'])
        require(fresh == plan['snapshot'], 'CONCURRENT_PRODUCT_CHANGE')
        private_write(manifest_path, manifest, exclusive=True)
    for index, batch in enumerate(plan['batches']):
        key = str(index + 1); saved = manifest['batches'].get(key)
        if existing:
            require(saved is not None and saved.get('ruleId'), 'RECONCILE_REQUIRED')
        else:
            require(read_products(api, batch['before']) == batch['before'], 'CONCURRENT_PRODUCT_CHANGE')
            instant = datetime.fromisoformat(batch['rule']['executionTime'])
            listing = api.post('/Product/LoadProductPriceScheduleList', {'userId': batch['scope']['operationUserId'],
                'beginDatetime': (instant - timedelta(days=2)).strftime('%Y-%m-%d 00:00:00'),
                'endDatetime': (instant + timedelta(days=2)).strftime('%Y-%m-%d 23:59:59'), 'keyword': batch['before'][0]['barcode']})
            require(listing.get('successed') is True and isinstance(listing.get('view'), str), 'SCHEDULE_LIST')
            require(batch['scope']['operationKey'] not in listing['view'], 'EXISTING_OPERATION')
            saved = {'stage': 'save_submitted'}; manifest['batches'][key] = saved; private_write(manifest_path, manifest)
            api.confirm_store()
            reply = api.post('/Product/SaveProductPriceSchedule', urllib.parse.parse_qsl(save_form(batch), keep_blank_values=True))
            require(reply.get('successed') is True and reply.get('ruleId') is not None and int(exact_id(reply['ruleId'])) > 0, 'SAVE_UNCERTAIN')
            saved.update(stage='saved', ruleId=exact_id(reply['ruleId'])); private_write(manifest_path, manifest)
        reply = api.post('/Product/FindProductPriceSchedule', {'ruleId': saved['ruleId']})
        require(reply.get('successed') is True, 'RULE_READBACK')
        rule = reply['rule']; state = verify_rule(batch, rule, saved['ruleId'])
        require(rule.get('syncPriceLabel') in (False, 0), 'UNEXPECTED_PRICE_LABEL')
        if not existing and state == 0:
            saved['stage'] = 'execute_submitted'; private_write(manifest_path, manifest); api.confirm_store()
            try: api.post('/Product/BatchProductPriceSchedule', {'id': saved['ruleId']})
            except Exception: saved['executionResponseUncertain'] = True
            private_write(manifest_path, manifest)
        reply = api.post('/Product/FindProductPriceSchedule', {'ruleId': saved['ruleId']})
        require(reply.get('successed') is True, 'RULE_READBACK')
        rule = reply['rule']; state = verify_rule(batch, rule, saved['ruleId'])
        report = verify_products(batch['before'], read_products(api, batch['before']), category, owner)
        results.append({**report, 'ruleId': saved['ruleId'], 'orderNumber': rule.get('orderNumber'), 'state': state})
        if not existing:
            saved.update(stage='complete' if state == 1 and report['verified'] else 'review_required', result=results[-1]); private_write(manifest_path, manifest)
        require(state == 1 and report['verified'], 'BATCH_RECONCILE_REQUIRED')
    after = scan_catalogue(api, plan['snapshot']['scope']); final = verify_catalogue(plan['snapshot'], after)
    return {**final, 'summary': plan['summary'], 'batches': results, 'readOnlyRecovery': existing, 'replayAllowed': False}


def main(argv=None):
    parser = PrivateArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('plan', 'verify', 'audit', 'apply'))
    for name in ('snapshot', 'after', 'plan', 'scope', 'output', 'journal-dir', 'operation-key', 'execution-time',
                 'origin', 'store', 'expected-user-id', 'project-dir', 'credential-file'):
        parser.add_argument('--' + name)
    parser.add_argument('--batch-size', type=int, default=100)
    args = parser.parse_args(argv)
    read = lambda name: json.loads(Path(name).read_text(encoding='utf-8-sig'))
    if args.mode == 'plan': result = prepare_plan(read(args.snapshot), args.operation_key, args.execution_time, args.batch_size)
    elif args.mode == 'verify': result = verify_catalogue(read(args.snapshot), read(args.after))
    else:
        scope = scope_input(read(args.scope)) if args.mode == 'audit' else scope_input(read(args.plan)['snapshot']['scope'])
        require(args.origin and args.store and exact_id(args.expected_user_id) == scope['operationUserId'], 'APPLY_SETUP_REQUIRED')
        session = AuditSession(args.origin, scope['operationUserId'])
        try:
            session.login(resolve_credentials(args.store, args.project_dir or os.getcwd(), args.credential_file))
            result = scan_catalogue(session, scope) if args.mode == 'audit' else execute_plan(session, read(args.plan), args.journal_dir)
        finally: session.close()
    if args.output: private_write(Path(args.output), result, exclusive=True)
    else: print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result.get('verified') is False else 0


if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as error:
        print(json.dumps({'error': error.code if isinstance(error, QueryError) else 'NORMAL_PRICE_FAILED',
            'hint': 'Check the Normal-price reference and private journal; never replay uncertain Save/Batch.'}), file=sys.stderr)
        sys.exit(1)
