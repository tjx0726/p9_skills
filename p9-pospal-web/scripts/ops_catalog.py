"""Ordinary product creation, narrow edits, copy and future price documents."""
from datetime import datetime, timedelta
from html import unescape
import urllib.parse
from zoneinfo import ZoneInfo

from ops_core import Form, decimal, encode, identity, independent, now, product_reads, shape, single, string, variable
from price_schedule import money, require, save_form
from product_variants import (barcode_seeds, exact_matches, find_exact, member_prices, positive, read_product,
                              writable_product)


def product(api, store, ref):
    """Known ID+UID avoids the enabled/disabled paging round-trip."""
    shape(ref, 'barcode', 'id uid')
    code = string(ref['barcode'])
    require(('id' in ref) == ('uid' in ref), 'PRODUCT_SEED')
    if 'id' in ref:
        seed = dict(id=identity(ref['id']), uid=identity(ref['uid']), userId=store)
        dto = read_product(api, seed)
    else:
        dto = single(find_exact(api, store, code), 'PRODUCT_MATCH')
    return checked_product(dto, store, code)


def checked_product(dto, store, code):
    p = dto['product']
    require(str(p['userId']) == store and p['barcode'] == code and p['enable'] == 1, 'PRODUCT_IDENTITY')
    require(not any(p.get(k) for k in ('IsBigProduct', 'IsCaseItemProduct', 'enableBatch', 'enableSN',
            'ignoreStock', 'noStock', 'isEnableVirtualStock')) and
            str(p.get('StockProductUid', p['uid'])) == str(p['uid']), 'SPECIAL_STOCK_UNIT')
    return p


def lookup_exact(ctx, store, code):
    """Read both status pages concurrently and resolve overlapping IDs only once."""
    groups = independent(ctx, lambda c: barcode_seeds(c.read, store, code, 1),
                         lambda c: barcode_seeds(c.read, store, code, 0))
    return exact_matches(ctx.read, store, code, groups)


def seed(p):
    return {k: str(p[k]) for k in ('barcode', 'id', 'uid')}


def projection(p):
    require(not p.get('UseSpec') and not p.get('specNum'), 'USE_PRODUCT_VARIANTS')
    current = dict(supplierName='', productionDate='', noStock=0, customerPrice=0)
    current.update(p)
    out = writable_product(current, allow_unitless=True)
    if 'customerPrice' not in p:
        out['customerPrice'] = None
    return out


def unclaimed(api, stores, codes):
    require(len(set(codes)) == len(codes), 'DUPLICATE_BARCODE')
    tasks = [(store, string(code)) for store in stores for code in codes]
    require(not any(product_reads(api, tasks, find_exact)), 'BARCODE_IN_USE')


def aliases(values):
    require(isinstance(values, list) and len(values) <= 40, 'ALIAS_INPUT')
    return [string(v) for v in values]


def make_new(template, fields):
    shape(fields, 'name barcode buyPrice sellPrice sellPrice2 customerPrice',
          'description pinyin aliases customerPrices')
    source = projection(template)
    require(not source['productUnitExchangeList'] and not source['baseUnitName'], 'UNIT_TEMPLATE')
    # Whitelist the few shared choices. Never inherit a description, SKU, image, brand or stock.
    out = {k: source[k] for k in ('userId', 'categoryUid', 'categoryName', 'supplierUid',
                                  'supplierName', 'isCustomerDiscount', 'baseUnitName')}
    tiers = fields.get('customerPrices', [])
    for tier in tiers:
        shape(tier, 'categoryUid price')
        identity(tier['categoryUid'])
    out.update(id='0', enable=1, name=string(fields['name']), barcode=string(fields['barcode']),
               stock=0, noStock=0, maxStock='', minStock='', productionDate='', shelfLife='',
               description=string(fields.get('description', ''), 2000, True),
               pinyin=string(fields.get('pinyin', ''), 120, True),
               productExtBarcodes=[{'extBarcode': c} for c in aliases(fields.get('aliases', []))],
               productCommonAttribute={}, productTags=[], productimages=[], supplierRangeList=[],
               customerPrices=member_prices(tiers), productUnitExchangeList=[])
    for k in ('sellPrice', 'sellPrice2', 'customerPrice'):
        out[k] = money(fields[k])
    require(decimal(fields['buyPrice']) >= 0, 'COST')
    out['buyPrice'] = str(fields['buyPrice'])
    return out


def check_product(p, expected):
    actual = projection(p)
    for k, value in expected.items():
        if k == 'id' and value == '0':
            continue
        if k in ('stock', 'buyPrice', 'sellPrice', 'customerPrice', 'sellPrice2') and value is not None:
            require(decimal(actual[k]) == decimal(value), 'PRODUCT_VALUE')
        elif k == 'productExtBarcodes':
            require(sorted(i['extBarcode'] for i in actual[k]) == sorted(i['extBarcode'] for i in value),
                    'ALIAS_READBACK')
        elif k == 'productCommonAttribute' and expected['id'] == '0' and not value:
            require(not actual[k].get('brandUid') or str(actual[k]['brandUid']) == '0', 'UNEXPECTED_BRAND')
        else:
            require(actual.get(k) == value, 'PRODUCT_READBACK')


def catalog(ctx):
    job = ctx.job
    action = ctx.action
    store = ctx.store(job['store'])
    actor = store
    if action == 'product.create':
        shape(job, 'key action store template product')
        original = product(ctx.read, store, job['template'])
        out = make_new(original, job['product'])
        codes = [out['barcode']] + [x['extBarcode'] for x in out['productExtBarcodes']]
        unclaimed(ctx.read, ctx.stores.values(), codes)
    elif action == 'product.copy':
        shape(job, 'key action store source')
        actor = ctx.parent
        require(store != actor, 'COPY_SCOPE')
        original = product(ctx.read, actor, job['source'])
        out = projection(original)
        require(decimal(out['stock']) == 0 and not out['productUnitExchangeList'], 'COPY_ZERO_ONLY')
        codes = [out['barcode']] + [x['extBarcode'] for x in out['productExtBarcodes']]
        unclaimed(ctx.read, [store], codes)
        out.update(id='0', stock=0)
    else:
        shape(job, 'key action store target set')
        shape(job['target'], 'barcode id uid')
        changes = job['set']
        shape(changes, '', 'name description pinyin addAliases')
        original = product(ctx.read, store, job['target'])
        out = projection(original)
        for k in changes.keys() - {'addAliases'}:
            out[k] = string(changes[k], 2000 if k == 'description' else 120, k != 'name')
        additions = aliases(changes.get('addAliases', []))
        unclaimed(ctx.read, [store], additions)
        out['productExtBarcodes'].extend({'extBarcode': c} for c in additions)
        require(out != projection(original), 'NO_CHANGE')
    report = dict(store=job['store'], fields=sorted(job.get('set', {})), stock=str(out['stock']),
                  categoryUid=out['categoryUid'], supplierUid=out['supplierUid'])
    if not ctx.apply:
        return report
    ctx.actor(actor)
    require(projection(product(ctx.read, str(original['userId']), seed(original))) == projection(original),
            'CONCURRENT_CHANGE')
    if action == 'product.copy':
        form = dict(productsJson=encode([out]), caseproductsJson='[]', specProductOrders='[]',
                    fromUserId=actor, userId=store)
    else:
        form = dict(productJson=encode(out))

    def verify(reply):
        if action == 'product.update':
            p = product(ctx.read, store, job['target'])
        else:
            dto = single(lookup_exact(ctx, store, out['barcode']), 'PRODUCT_MATCH')
            p = checked_product(dto, store, out['barcode'])
        if action in ('product.copy', 'product.update'):
            require(str(p['uid']) == str(original['uid']), 'PRODUCT_UID')
        if reply.get('productUid'):
            require(str(p['uid']) == str(reply['productUid']), 'PRODUCT_UID')
        check_product(p, {**out, 'userId': store})
        tasks = [(store, code) for code in job.get('set', {}).get('addAliases', [])]
        matches = ([lookup_exact(ctx, store, tasks[0][1])] if len(tasks) == 1 else
                   product_reads(ctx.read, tasks, find_exact))
        for hits in matches:
            match = single(hits, 'ALIAS_READBACK')
            require(str(match['product']['uid']) == str(p['uid']), 'ALIAS_READBACK')
        return dict(report, id=positive(p['id']), uid=positive(p['uid']))

    return ctx.write(action, actor, form, verify)


def price_row(p, line):
    uid = positive(p['uid'])
    old = money(p['sellPrice'])
    require(old == money(line['old']) and decimal(old) > 0, 'PRICE_CHANGED')
    tiers = member_prices(p['customerPrices'])
    require(all('categoryUid' in t and t['salable'] == 1 for t in tiers), 'SPECIAL_TIER')
    changes = line.get('tiers', {})
    require(isinstance(changes, dict) and changes.keys() <= {t['categoryUid'] for t in tiers},
            'MISSING_TIER')
    rows = [dict(productUid=uid, customerCategoryUid=t['categoryUid'],
                 price=money(changes.get(t['categoryUid'], t['price']))) for t in tiers]
    row = dict(productUid=uid, oldSellPrice=old, presetPrice=money(line['price']),
               sellPrice2=money(p['sellPrice2']), priceLabel=None, productCustomerPrices=rows)
    row.update({t['customerCategoryUid']: t['price'] for t in rows})
    return row


SCHEDULE_ZONE = ZoneInfo('Asia/Shanghai')


def schedule_clock(ctx):
    """Check the price form's own clock. This zone is specific to the P9 scheduler."""
    start = now().timestamp()
    page = ctx.read.request('/Product/ProductPriceScheduleOrder')
    stamp = variable(page, 'dbRule')['createdDatetime']
    server = datetime.strptime(stamp, '%Y-%m-%d %H:%M:%S').replace(tzinfo=SCHEDULE_ZONE)
    require(start - 60 <= server.timestamp() <= now().timestamp() + 60, 'SCHEDULE_CLOCK_MISMATCH')
    return server


def schedule_times(value, *, future=True):
    wall = datetime.strptime(value, '%Y-%m-%d %H:%M')
    london = wall.replace(tzinfo=ZoneInfo('Europe/London'))
    require(london.utcoffset() == london.replace(fold=1).utcoffset(), 'DST_TRANSITION')
    require(not future or london > now(), 'FUTURE_LOCAL_TIME_REQUIRED')
    return london, london.astimezone(SCHEDULE_ZONE)


def schedule_list(ctx, instant):
    for when in {now().astimezone(SCHEDULE_ZONE).date(), instant.date()}:
        listing = ctx.read.post('/Product/LoadProductPriceScheduleList', dict(
            userId=ctx.parent, beginDatetime=str(when - timedelta(days=2)) + ' 00:00:00',
            endDatetime=str(when + timedelta(days=2)) + ' 23:59:59', keyword=''))
        require(isinstance(listing.get('view'), str), 'SCHEDULE_LIST')
        yield listing['view']


def verify_schedule(saved, rid, parent, stores, when, key, discounts):
    require(positive(saved['id']) == rid and positive(saved['userId']) == parent
            and sorted(map(positive, saved['assignUserIds'])) == sorted(stores)
            and saved['state'] in (0, 1) and str(saved['executionType']) == '1'
            and saved['executionTime'] == when and '[' + key + ']' in saved['remark'],
            'SCHEDULE_READBACK')
    rows = saved['products']
    require(len(rows) == len(discounts), 'PRICE_COUNT')
    for d in discounts:
        r = single([r for r in rows if str(r['productTxtUid']) == d['productUid']], 'PRICE_UID')
        require(money(r['presetPrice']) == d['presetPrice'] and
                sorted((positive(t['customerCategoryTxtUid']), money(t['price'])) for t in r['productCustomerPrices'])
                == sorted((t['customerCategoryUid'], t['price']) for t in d['productCustomerPrices']), 'PRICE_VALUE')


def price(ctx):
    job = ctx.job
    inspect = ctx.action == 'price.inspect'
    shape(job, 'action stores lines executeAt ' + ('operationKey ruleId' if inspect else 'key'), 'remark')
    if inspect:
        rid = identity(job['ruleId'])
        key = string(job['operationKey'], 64)
    require(isinstance(job['stores'], list) and job['stores'], 'STORES')
    stores = [ctx.store(s) for s in job['stores']]
    require(len(set(stores)) == len(stores), 'STORE_SCOPE')
    local, instant = schedule_times(job['executeAt'], future=not inspect)
    require(isinstance(job['lines'], list) and 0 < len(job['lines']) <= 100, 'LINE_COUNT')
    discounts, tasks = [], []
    for line in job['lines']:
        shape(line, 'barcode old price', 'tiers refs')
        refs = line.get('refs', {})
        require(isinstance(refs, dict) and refs.keys() <= set(job['stores']), 'STORE_SCOPE')
        for alias, store in zip(job['stores'], stores):
            ref = refs.get(alias, {})
            shape(ref, '', 'id uid')
            tasks.append((store, dict(ref, barcode=line['barcode'])))
    if inspect:
        saved = ctx.read.post('/Product/FindProductPriceSchedule', {'ruleId': rid})['rule']
        before = product_reads(ctx.read, tasks, product)
    else:
        before, server = independent(ctx, lambda c: product_reads(c.read, tasks, product), schedule_clock)
        require(instant > server, 'FUTURE_LOCAL_TIME_REQUIRED')
    for n, line in enumerate(job['lines']):
        entries = before[n*len(stores):(n+1)*len(stores)]
        if inspect and saved.get('state') == 1:
            # Compare every live store and every existing tier with the saved target.
            expected = line.get('tiers', {})
            require(isinstance(expected, dict), 'MISSING_TIER')
            for p in entries:
                tiers = {t['categoryUid']: money(t['price']) for t in member_prices(p['customerPrices'])}
                require(all(tiers.get(k) == money(v) for k, v in expected.items()), 'LIVE_TIER_CHANGED')
            line = dict(line, old=line['price'])
        current = [price_row(p, line) for p in entries]
        require(all(row == current[0] for row in current), 'DIFFERENT_STORE_PRICES')
        discounts.append(current[0])
    require(len({r['productUid'] for r in discounts}) == len(discounts), 'DUPLICATE_PRODUCT')
    rule = dict(id='0', userId=ctx.parent, assignUserIds=stores, executionType='1',
                executionTime=instant.strftime('%Y-%m-%d %H:%M:00'),
                remark=(string(job.get('remark', ''), 120, True) + ' [' + ctx.key + ']').strip())
    plan = dict(rule=rule, productDiscounts=discounts)
    report = dict(stores=job['stores'], lines=len(discounts), executeAt=local.strftime('%Y-%m-%d %H:%M:00'),
                  timeZone='Europe/London', serverExecuteAt=rule['executionTime'], serverZone=SCHEDULE_ZONE.key)
    if inspect:
        verify_schedule(saved, rid, ctx.parent, stores, rule['executionTime'], key, discounts)
        return dict(report, ruleId=rid, state='executed' if saved['state'] == 1 else 'scheduled',
                    livePricesVerified=saved['state'] == 1)
    if not ctx.apply:
        return report
    for html in schedule_list(ctx, instant):
        require(ctx.key not in unescape(html), 'EXISTING_OPERATION')

    def verify(reply):
        if reply.get('ruleId'):
            rid = positive(reply['ruleId'])
        else:
            matches = {a['data'] for html in schedule_list(ctx, instant) for a, cells in Form(html).rows
                       if 'data' in a and any('[' + ctx.key + ']' in cell for cell in cells)}
            rid = positive(single(list(matches), 'UNRESOLVED_SCHEDULE'))
        saved = ctx.read.post('/Product/FindProductPriceSchedule', {'ruleId': rid})['rule']
        verify_schedule(saved, rid, ctx.parent, stores, rule['executionTime'], ctx.key, discounts)
        require(saved['state'] == 0, 'SCHEDULE_READBACK')
        after = product_reads(ctx.read, [(str(p['userId']), seed(p)) for p in before], product)
        for p, fresh in zip(before, after):
            require(all(fresh.get(k) == p.get(k) for k in ('sellPrice', 'sellPrice2', 'customerPrices',
                        'customerPrice', 'buyPrice', 'stock')), 'EARLY_OR_CONCURRENT_CHANGE')
        return dict(report, ruleId=rid, state='scheduled')

    fields = urllib.parse.parse_qsl(save_form(plan), keep_blank_values=True)
    require(instant > now(), 'FUTURE_LOCAL_TIME_REQUIRED')
    return ctx.write(ctx.action, ctx.parent, fields, verify)
