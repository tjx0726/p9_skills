"""Supplier orders, approval and partial/full purchase-linked receipts."""
from decimal import Decimal

from ops_core import Form, decimal, decode, encode, identity, independent, shape, string, variable
from ops_stock import (amount, base_unit, check_stock, cost, duplicate, flow, items, listing,
                       quantities, stock_products, verify_items)
from product_variants import positive, require

APPROVED = ('待入库', '部分入库', '已入库')


def purchase_detail(ctx, store, pid, supplier, number, orders=None):
    if orders is None:
        orders = listing(ctx, store, True)
    require(pid in orders, 'PURCHASE_OUTSIDE_WINDOW')
    row = orders[pid]
    attrs = row['attrs']
    require(attrs['data-supplieruid'] == supplier and attrs['data-ordernumber'] == number,
            'PURCHASE_IDENTITY')
    result = ctx.read.post('/ProductPurchase/FindProductPurchaseWithItems', dict(id=pid, mergeModify=False))
    extra = result['exData']
    view = extra['viewModel']
    require(str(view['id']) == pid and view['orderNumber'] == number, 'PURCHASE_IDENTITY')
    lines = {}
    detail = {x['barcode']: x for x in view['items']}
    require(len(detail) == len(view['items']) > 0, 'PURCHASE_DUPLICATES')
    for attr, _ in Form(result['view']).rows:
        if 'data-json' not in attr:
            continue
        code = attr['data-barcode']
        current = decode(attr['data-json'])
        obj = detail[code]
        require(code not in lines and str(obj['productPurchaseUserId']) == store and
                str(obj['productPurchaseUid']) == attrs['data-uid'], 'PURCHASE_LINK')
        require(not obj.get('enableBatch') and not obj.get('enableSN') and not obj.get('taxRate'),
                'SPECIAL_RECEIPT')
        base_unit(obj, 'ProductUnitExchangeList')
        require((obj.get('baseUnitName') or '') == (attr.get('data-baseunitname') or ''), 'UNIT_CHANGED')
        paid, gift, done, free, pending = (decimal(current[k]) for k in (
            'quantity', 'giftQuantity', 'stockFlowQuantity', 'stockFlowGiftQuantity',
            'unConfirmedStockFlowQuantity'))
        require(paid == decimal(obj['quantity']) and gift == decimal(obj['giftQuantity'])
                and 0 <= done <= paid and 0 <= free <= gift and pending >= 0, 'PURCHASE_QUANTITY')
        # Observed rows carry the entire outstanding paid + gift count here.
        # Actual pending inbound documents are checked in the stock-flow list.
        require(pending in (0, paid + gift - done - free), 'UNCONFIRMED_QUANTITY')
        price = decimal(obj['purchasePrice'])
        require(price >= 0 and decimal(obj['amount']) == amount(paid, price), 'PURCHASE_AMOUNT')
        lines[code] = dict(uid=positive(obj['productUid']), quantity=paid, gift=gift,
                           paidReceived=done, giftReceived=free, openPaid=paid-done, openGift=gift-free,
                           unconfirmed=pending, cost=price, unit=obj.get('baseUnitName') or '',
                           enabled=str(current.get('productEnable')) == '1')
    require(lines.keys() == detail.keys(), 'PURCHASE_COVERAGE')
    require(sum(x['paidReceived'] + x['giftReceived'] for x in lines.values()) ==
            decimal(row['实收量'].replace(',', '')), 'PURCHASE_TOTAL')
    state = row['订单状态']
    if state in APPROVED:
        require(row['审核人'] not in ('', '-') and row['审核时间'] not in ('', '-'), 'APPROVAL_UNCLEAR')
    return dict(purchaseId=pid, number=number, status=state, lines=lines, settings=result.get('wf'),
                files=view.get('productPurchaseFiles'), special=any(extra.get(k) for k in
                ('hasProductAreaAuth', 'isChainStoreSupply', 'manageProductionDate')))


def report(doc):
    lines = {code: {k: str(x) for k, x in row.items() if k != 'enabled'} for code, row in doc['lines'].items()}
    return dict(purchaseId=doc['purchaseId'], number=doc['number'], status=doc['status'], lines=lines)


def create(ctx, store, supplier):
    job = ctx.job
    shape(job, 'action key store supplierUid reference lines basis', 'days')
    require(job['basis'] == 'GBP-net', 'PROCUREMENT_BASIS')
    reference = string(job['reference'], 80)
    require(len(reference) >= 4, 'DOCUMENT_REFERENCE')
    order_lines = items(job)
    flows, orders, products = independent(ctx, lambda c: listing(c, store),
        lambda c: listing(c, store, True), lambda c: stock_products(c, store, order_lines))
    duplicate(ctx, store, reference, orders, flows)
    # A live submission gets its defaults from the actual purchasing actor.
    api = ctx.actor(store) if ctx.apply else ctx.read
    text = api.request('/ProductPurchase/AddNewProductPurchase')
    form = Form(text)
    config, db = variable(text, 'constCfg'), variable(text, 'dbPurchase')
    require(str(db['id']) == '0' and str(db['userId']) in ('0', store, api.user_id)
            and config['hasTax'] is False and not config['IsChainStoreSupply']
            and not config['IsAudit'], 'PURCHASE_CONFIGURATION')
    require(store in {str(x['value']) for x in variable(text, 'storeOptions')}, 'PURCHASE_STORE')
    number = string(form.field('orderNumber')['data'])
    require(not any(row['采购订单号'] == number for row in orders.values()), 'EXISTING_ORDER_NUMBER')
    limit = '1' if config['ForceLimitSupplierProduct'] else str(db['limitSupplierProduct'])
    require(limit in ('0', '1'), 'SUPPLIER_SETTING')
    header = dict(id=0, userId=store, supplierUid=supplier, orderNumber=number,
                  createdDatetime=string(form.field('pp_createdDatetime')['value']),
                  rationBeginDate=form.field('pp_rationBeginDate').get('value', ''),
                  deliveryDate=form.field('pp_deliveryDate').get('value', ''),
                  limitSupplierProduct=limit, remarks=reference + ' [' + ctx.key + ']',
                  productPurchaseFiles=[], items=[])
    require(header['deliveryDate'] or not config['RequireProductPurchaseDeliveryDate'], 'DELIVERY_REQUIRED')
    total = Decimal(0)
    for code, line in order_lines.items():
        shape(line, 'barcode quantity cost', 'gift ref remark')
        qty, gift = quantities(line, True)
        unit_cost = cost(line)
        p = products[code]
        require(not p['baseUnitName'], 'PURCHASE_CREATE_UNIT')
        require(str(p['supplierUid']) == supplier or (limit == '0' and str(p['supplierUid']) == '0'),
                'SUPPLIER_RESTRICTION')
        subtotal = amount(qty, unit_cost)
        total += subtotal
        header['items'].append(dict(productUid=positive(p['uid']), barcode=code, quantity=qty,
            giftQuantity=gift, purchasePrice=str(unit_cost), remark=string(line.get('remark', ''), 200, True),
            productSellPrice=p['sellPrice'], amount=str(subtotal), ItemTagMappings=[]))
    preview = dict(lines=len(order_lines), totalGBP=str(total), supplierUid=supplier)
    if not ctx.apply:
        return preview

    def verify(reply):
        updated = listing(ctx, store, True)
        pid = positive(reply['purchaseId']) if reply else next(
            (i for i, r in updated.items() if r['采购订单号'] == number and ctx.key in r['备注']), None)
        doc = purchase_detail(ctx, store, pid, supplier, number, updated)
        require(ctx.key in updated[pid]['备注'] and reference in updated[pid]['备注']
                and doc['status'] in ('待审核', '待入库') and len(doc['lines']) == len(order_lines), 'ORDER_STATE')
        for row in header['items']:
            got = doc['lines'][row['barcode']]
            require((got['uid'], got['quantity'], got['gift'], got['cost']) ==
                    (row['productUid'], row['quantity'], row['giftQuantity'], decimal(row['purchasePrice']))
                    and got['paidReceived'] == got['giftReceived'] == 0, 'ORDER_READBACK')
        return dict(preview, **report(doc))

    return ctx.write(ctx.action, store, {'productPurchaseJson': encode(header)}, verify, number=number)


def confirm(ctx, store, supplier, doc):
    if doc['status'] in APPROVED:
        return dict(report(doc), alreadyApproved=True, changed=False)
    require(doc['status'] == '待审核' and (doc['settings'] or {}).get('OrderAudit') == 1
            and doc['files'] == [], 'APPROVAL_WORKFLOW')
    if not ctx.apply:
        return report(doc)
    actor = ctx.actor(store)
    cfg = variable(actor.request('/ProductPurchase/AddNewProductPurchase'), 'constCfg')
    require(cfg.get('CanAuditProductPurchase') and cfg.get('ProductPurchaseOrderAuditEnabled'), 'AUDIT_RIGHTS')
    pid = doc['purchaseId']

    def verify(reply):
        after = purchase_detail(ctx, store, pid, supplier, doc['number'])
        require(after['status'] == '待入库' and after['lines'] == doc['lines'], 'APPROVAL_READBACK')
        return report(after)

    require(purchase_detail(ctx, store, pid, supplier, doc['number']) == doc, 'CONCURRENT_CHANGE')
    return ctx.write(ctx.action, store, dict(id=pid, auditRemarks=string(ctx.job.get('remark', ''), 160, True),
                    productPurchaseFiles='[]', eidtFile=True), verify, purchaseId=pid)


def receipt_baseline(ctx, store, pid, supplier, number, incoming):
    return independent(ctx, lambda c: listing(c, store),
        lambda c: purchase_detail(c, store, pid, supplier, number),
        lambda c: stock_products(c, store, incoming))


def receive(ctx, store, supplier, pid, number):
    job = ctx.job
    incoming = items(job)
    reference = string(job['reference'], 80)
    require(len(reference) >= 4, 'DOCUMENT_REFERENCE')
    existing, doc, products = receipt_baseline(ctx, store, pid, supplier, number, incoming)
    require(doc['status'] in ('待入库', '部分入库') and not doc['special']
            and (doc['settings'] or {}).get('ConfirmStockIn') == 0, 'DIRECT_RECEIPT_UNAVAILABLE')
    for row in existing.values():
        if row['采购单据号'] == doc['number']:
            require('已完成进货' in row['状态'] and reference.casefold() not in row['备注'].casefold()
                    and ctx.key not in row['备注'], 'PENDING_OR_DUPLICATE_RECEIPT')
    body = dict(needCorfirm='0', remarks=reference + ' [' + ctx.key + ']', expressInfo=None, items=[])
    for code, line in incoming.items():
        shape(line, 'barcode quantity cost receivedPaid receivedGift', 'gift ref')
        qty, gift = quantities(line, True)
        old = doc['lines'][code]
        require(old['enabled'] and cost(line) == old['cost'] and
                (decimal(line['receivedPaid']), decimal(line['receivedGift'])) ==
                (old['paidReceived'], old['giftReceived']), 'RECEIPT_BASELINE')
        require(qty <= old['openPaid'] and gift <= old['openGift'], 'RECEIPT_RECONCILE')
        p = products[code]
        require(positive(p['uid']) == old['uid'] and p['baseUnitName'] == old['unit'], 'PRODUCT_IDENTITY')
        require(str(p['supplierUid']) == supplier or (str(p['supplierUid']) == '0' and
                job.get('allowSupplierFill') is True), 'SUPPLIER_EFFECT')
        body['items'].append(dict(barcode=code, quantity=qty, giftQuantity=gift, buyPrice=str(old['cost']),
                                  productUnitExchange=base_unit(p)))
    if not ctx.apply:
        preview = {}
        for code, line in incoming.items():
            qty, gift = quantities(line, True)
            old = doc['lines'][code]
            stock = decimal(products[code]['stock'])
            preview[code] = dict(paid=qty, gift=gift, before=str(stock), after=str(stock + qty + gift),
                                 openPaidAfter=str(old['openPaid'] - qty), openGiftAfter=str(old['openGift'] - gift))
        return dict(report(doc), receiving=preview)
    ctx.actor(store)
    require(purchase_detail(ctx, store, pid, supplier, doc['number']) == doc, 'CONCURRENT_CHANGE')

    def verify(reply):
        def verify_inbound(c):
            sfid = positive(reply['sfId']) if reply else next((i for i, r in listing(c, store).items()
                if i not in existing and c.key in r['备注'] and r['采购单据号'] == doc['number']), None)
            inbound = flow(c, sfid, store, (12,))
            require(str(inbound['productPurchaseId']) == pid and inbound['confirmed'] == 1
                    and str(inbound['stockFlowExt']['supplierUid']) == supplier
                    and not inbound.get('prevStockFlowId'), 'RECEIPT_LINK')
            verify_items(inbound, products, incoming, supplier)
            sn = check_stock(c, products, incoming, 1, inbound, supplier=supplier)
            return sfid, sn

        (sfid, sn), after = independent(ctx, verify_inbound,
            lambda c: purchase_detail(c, store, pid, supplier, doc['number']))
        require(after['lines'].keys() == doc['lines'].keys(), 'RECEIPT_SCOPE')
        for code, old in doc['lines'].items():
            row = after['lines'][code]
            qty, gift = quantities(incoming[code], True) if code in incoming else (0, 0)
            require(all(row[k] == old[k] for k in ('quantity', 'gift', 'uid', 'cost'))
                    and row['paidReceived'] == old['paidReceived'] + qty
                    and row['giftReceived'] == old['giftReceived'] + gift, 'RECEIPT_QUANTITIES')
        partial = any(r['openPaid'] + r['openGift'] for r in after['lines'].values())
        require(after['status'] == ('部分入库' if partial else '已入库'), 'RECEIPT_STATE')
        return dict(report(after), inboundId=sfid, flowNumber=sn)

    form = dict(productPurchaseId=pid, continueNotifyWhenPending=False, stockOrderJson=encode(body))
    return ctx.write(ctx.action, store, form, verify, purchaseId=pid,
                     stock={k: str(v['stock']) for k, v in products.items()})


def purchase(ctx):
    job = ctx.job
    store, supplier = ctx.store(job['store']), identity(job['supplierUid'])
    if ctx.action == 'purchase.create':
        return create(ctx, store, supplier)
    fields = 'action store supplierUid purchaseId number'
    if ctx.action == 'purchase.receive':
        shape(job, fields + ' key lines reference', 'days allowSupplierFill')
        return receive(ctx, store, supplier, identity(job['purchaseId']), string(job['number']))
    elif ctx.action == 'purchase.confirm':
        shape(job, fields + ' key', 'days remark')
    else:
        shape(job, fields, 'days')
    doc = purchase_detail(ctx, store, identity(job['purchaseId']), supplier, string(job['number']))
    if ctx.action == 'purchase.inspect':
        return report(doc)
    return confirm(ctx, store, supplier, doc)
