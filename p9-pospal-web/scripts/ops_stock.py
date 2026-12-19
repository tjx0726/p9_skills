"""Purchase/transfer list readers and movement checks for ordinary base units."""
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from ops_catalog import product, seed
from ops_core import Form, decimal, independent, now, product_reads, shape, single, string
from product_variants import positive, require


def window(job):
    days = job.get('days', 30)
    require(type(days) is int and 1 <= days <= 180, 'DATE_WINDOW')
    today = now().date()
    return ((today - timedelta(days=days)).strftime('%Y.%m.%d 00:00'),
            (today + timedelta(days=1)).strftime('%Y.%m.%d 23:59'))


def listing(ctx, store, purchases=False):
    """Complete all status pages, retaining scoped record IDs and native table headings."""
    start, end = window(ctx.job)
    filters = dict(userId=store, cashierUid='', supplierUid='', timeType=0)
    if purchases:
        route = '/ProductPurchase/LoadProductPurchase'
        filters.update(beginDatetime=start, endDatetime=end, keyword='', status='[]', payStatus='')
    else:
        route = '/StockFlow/LoadStockFlow'
        filters.update(beginTime=start, endTime=end, sn='', stockFlowType='', stockFlowState='')
    count = ctx.read.post(route + 'Summary', filters)['totalRecord']
    require(type(count) is int and 0 <= count <= 3000, 'LIST_SCOPE')
    result = {}
    for index in range(1, (count + 99) // 100 + 1):
        page = ctx.read.post(route + 'ByPage', dict(filters, pageIndex=index, pageSize=100))
        table = Form(page['contentView'])
        for attrs, cells in table.rows:
            if 'data' not in attrs:
                continue
            require(len(cells) == len(table.headings) and '备注' in table.headings, 'LIST_HEADERS')
            row = dict(zip(table.headings, cells))
            key = attrs['data']
            require(key and key not in result, 'LIST_DUPLICATE')
            if purchases:
                require(attrs['data-userid'] == store and attrs['data-ordernumber'] == row['采购订单号'],
                        'PURCHASE_LIST_SCOPE')
            result[key] = dict(row, attrs=attrs)
    require(len(result) == count, 'LIST_COVERAGE')
    return result


def duplicate(ctx, store, reference, orders=None, flows=None):
    rows = list((listing(ctx, store) if flows is None else flows).values())
    if orders is not None:
        rows.extend(orders.values())
    for row in rows:
        text = ' '.join(str(row.get(k, '')) for k in ('备注', '采购订单号', '采购单据号', '订货单号'))
        require(reference.casefold() not in text.casefold() and ctx.key.casefold() not in text.casefold(),
                'EXISTING_DOCUMENT')


def stock_product(api, store, line):
    ref = line.get('ref', {})
    shape(ref, '', 'id uid')
    p = product(api, store, dict(ref, barcode=line['barcode']))
    base_unit(p)
    return p


def stock_products(ctx, store, lines):
    tasks = [(store, line) for line in lines.values()]
    return dict(zip(lines, product_reads(ctx.read, tasks, stock_product)))


def base_unit(p, field='productUnitExchangeList'):
    units, name = p[field], p.get('baseUnitName')
    if not units and not name:
        return None
    u = single(units, 'UNIT_CONVERSION_REQUIRED')
    require(name and u['isBase'] == 1 and u['productUnitName'] == name and
            u['unitQuantity'] == u['baseUnitQuantity'] == 1 and p.get('UnitName', name) == name,
            'UNIT_CONVERSION_REQUIRED')
    return {'productUnitName': name}


def quantities(line, gifts):
    qty = line['quantity']
    gift = line.get('gift', 0)
    require(all(type(n) is int and 0 <= n <= 999999 for n in (qty, gift)) and qty + gift > 0
            and (gifts or gift == 0), 'BASE_QUANTITY')
    return qty, gift


def cost(line):
    price = decimal(line['cost'])
    require(price >= 0 and price.as_tuple().exponent >= -6, 'UNIT_COST')
    return price


def amount(qty, price):
    return (qty * price).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def items(job):
    lines = job['lines']
    require(isinstance(lines, list) and 0 < len(lines) <= 100, 'LINE_COUNT')
    by_code = {string(row['barcode']): row for row in lines}
    require(len(by_code) == len(lines), 'DUPLICATE_BARCODE')
    return by_code


def flow(ctx, flow_id, store, types):
    doc = ctx.read.post('/StockFlow/LoadStockFlowJson', {'stockFlowId': positive(flow_id)})['stockFlow']
    require(positive(doc['id']) == str(flow_id) and str(doc['toUserId']) == store
            and int(doc['stockflowTypeNumber']) in types and doc['confirmed'] in (0, 1), 'FLOW_SCOPE')
    return doc


def verify_items(document, products, lines, supplier=None):
    entries = document['stockFlowItems']
    require(len(entries) == len(lines) and {x['barcode'] for x in entries} == lines.keys(), 'FLOW_LINES')
    for row in entries:
        code = row['barcode']
        line = lines[code]
        qty, gift = quantities(line, supplier is not None)
        price = cost(line)
        ext = row.get('stockFlowItemExt') or {}
        require(str(row['productUid']) == str(products[code]['uid']) and
                str(row['stockflowid']) == str(document['id']) and decimal(row['updateStock']) == qty
                and decimal(ext.get('giftBaseUnitQuantity', 0)) == gift and decimal(row['buyPrice']) == price
                and decimal(row['amount']) == amount(qty, price), 'FLOW_LINE_VALUE')
        if supplier:
            require(str(row['supplierUid']) == supplier, 'FLOW_SUPPLIER')


def flow_number(ctx, store, doc, linked=None):
    records = listing(ctx, store)
    if str(doc['id']) in records:
        row = records[str(doc['id'])]
    else:
        # A merged transfer row can show the outward ID on both sides.
        require(linked is not None and str(linked['orderNumber']) == str(doc['orderNumber']), 'FLOW_LIST')
        row = single([r for r in records.values() if r['新货流单号'] == str(doc['orderNumber'])], 'FLOW_LIST')
    require(row['新货流单号'] == str(doc['orderNumber']) and row['货流单号'], 'DOCUMENT_NUMBER')
    return row['货流单号']


def check_ledger(ctx, products, lines, direction, doc, linked=None):
    store = positive(next(iter(products.values()))['userId'])
    number = flow_number(ctx, store, doc, linked)
    start, end = window(ctx.job)
    for code, old in products.items():
        qty, gift = quantities(lines[code], True)
        response = ctx.read.post('/Inventory/LoadStockChangeHistory', dict(
            userId=store, barcode=code, beginDateTime=start, endDateTime=end, changeType='allStockChange'))
        # The exact-barcode history can return productUid "0". In that case the
        # scoped SKU read and the document's own item UID are still mandatory.
        movements = [r for r in response['stockChangeLogs'] if str(r.get('linkKey')) == number
                     and str(r.get('productUid')) in ('0', str(old['uid'])) and
                     r.get('changeType') == ('stockOut' if direction < 0 else 'stockIn')
                     and str(r.get('stockflowTypeNumber')) == str(doc['stockflowTypeNumber'])]
        # Native updateQuantity is a positive magnitude for both directions.
        values = [decimal(r['updateQuantity']) for r in movements]
        require(values and min(values) > 0 and sum(values) == qty + gift, 'LEDGER_DELTA')
    return number


def check_stock(ctx, products, lines, direction, doc=None, linked=None, supplier=None):
    store = positive(next(iter(products.values()))['userId'])
    def refresh(c):
        return product_reads(c.read, [(store, seed(p)) for p in products.values()], product)
    if doc:
        sn, after = independent(ctx, lambda c: check_ledger(c, products, lines, direction, doc, linked), refresh)
    else:
        after = refresh(ctx)
    current = {p['barcode']: p for p in after}
    for code, old in products.items():
        qty, gift = quantities(lines[code], True)
        fresh = current[code]
        require(decimal(fresh['stock']) - decimal(old['stock']) == direction * (qty + gift), 'STOCK_DELTA')
        if supplier:
            require(str(fresh['supplierUid']) in (str(old['supplierUid']), supplier), 'SUPPLIER_SIDE_EFFECT')
        require(all(fresh.get(k) == old.get(k) for k in ('sellPrice', 'sellPrice2', 'customerPrices',
                'barcode', 'baseUnitName')), 'UNEXPECTED_PRODUCT_CHANGE')
    if doc:
        return sn
