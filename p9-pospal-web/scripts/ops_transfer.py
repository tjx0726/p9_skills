"""Only the three-stage transfer workflow. Bind both numeric documents and ledgers."""
from ops_core import Form, decimal, encode, identity, independent, product_reads, shape, single, string, variable
from ops_stock import (amount, base_unit, check_ledger, check_stock, cost, duplicate, flow, items, listing, quantities,
                       stock_product, verify_items)
from product_variants import positive, require


def workflow(ctx, source):
    result = ctx.read.post('/StockFlow/LoadUserProcessSetting', dict(userId=source, processType=5))
    flags = result['wf']['StockFlowOut']
    require(flags.get('ConfirmStockOut') == flags.get('ConfirmStockIn') == 1, 'COMBINED_WORKFLOW')


def paired(ctx, source, destination, oid, lines, left, right):
    outward = flow(ctx, oid, source, (13,))
    require(str(outward['nextStockFlowUserId']) == destination and not outward.get('productPurchaseId')
            and not outward.get('IsMultipleRation'), 'TRANSFER_DESTINATION')
    verify_items(outward, left, lines)
    inbound = None
    if outward['confirmed']:
        inbound = flow(ctx, positive(outward['nextStockFlowId']), destination, (12, 15))
        require(str(inbound['prevStockFlowId']) == oid and not inbound.get('productPurchaseId')
                and outward['orderNumber'] == inbound['orderNumber'], 'TRANSFER_LINK')
        verify_items(inbound, right, lines)
    else:
        require(str(outward.get('nextStockFlowId')) in ('None', '0'), 'UNEXPECTED_INBOUND')
    return outward, inbound


def state(outward, inbound):
    return dict(outId=positive(outward['id']), outUid=positive(outward['uid']),
                number=outward['orderNumber'], dispatched=bool(outward['confirmed']),
                inId=positive(inbound['id']) if inbound else None, received=bool(inbound and inbound['confirmed']))


def transfer(ctx):
    job = ctx.job
    action = ctx.action
    base = 'action source destination lines'
    if action == 'transfer.create':
        shape(job, base + ' key reference valuation', 'days')
        require(job['valuation'] in ('last', 'average'), 'VALUATION')
        require(len(string(job['reference'], 80)) >= 4, 'DOCUMENT_REFERENCE')
    elif action == 'transfer.inspect':
        shape(job, base + ' outId', 'days')
    else:
        shape(job, base + ' key outId outUid number' + (' inId' if action == 'transfer.receive' else ''), 'days')
    source, destination = ctx.store(job['source']), ctx.store(job['destination'])
    require(source != destination, 'SAME_STORE')
    lines = items(job)
    tasks = []
    for code, line in lines.items():
        shape(line, 'barcode quantity cost', 'sourceRef destinationRef')
        quantities(line, False)
        cost(line)
        tasks.extend([(source, dict(barcode=code, ref=line.get('sourceRef', {}))),
                      (destination, dict(barcode=code, ref=line.get('destinationRef', {})))])
    # The London actor owns all three submissions. Only the document and ledger scopes vary.
    def products(c):
        return product_reads(c.read, tasks, stock_product)

    if action == 'transfer.create':
        snapshots, _, _, text = independent(ctx, products, lambda c: workflow(c, source),
            lambda c: duplicate(c, source, job['reference']), lambda c: c.read.request('/StockFlow/StockFlowOut'))
    elif action == 'transfer.inspect':
        snapshots = products(ctx)
    else:
        snapshots, _ = independent(ctx, products, lambda c: workflow(c, source))
    left, right = dict(zip(lines, snapshots[::2])), dict(zip(lines, snapshots[1::2]))
    for code, line in lines.items():
        qty = line['quantity']
        require(positive(left[code]['uid']) == positive(right[code]['uid'])
                and left[code]['baseUnitName'] == right[code]['baseUnitName'], 'CROSS_STORE_SKU')
        if action in ('transfer.create', 'transfer.dispatch'):
            require(decimal(left[code]['stock']) >= qty, 'INSUFFICIENT_STOCK')
    if action == 'transfer.create':
        form = Form(text)
        uid = positive(form.field('stockFlowUid')['value'])
        button = single([a for a in form.tags if a.get('data-flag') == '1'
                         and 'btnCreateStockFlowOut' in a.get('class', '').split()], 'TRANSFER_BUTTON')
        require(button['data'] == '1' and 'data-next' not in button, 'COMBINED_WORKFLOW')
        for selector, store in (('storeOutOptions', source), ('storeInOptions', destination)):
            require(store in {str(r['value']) for r in variable(text, selector)}, 'TRANSFER_SELECTOR')
        order = dict(id=0, uid=uid, fromUserId=source, toUserId=destination, stockflowTypeNumber='13',
                     remarks=job['reference'] + ' [' + ctx.key + ']', needCorfirm='1', ProductAreaUid=None,
                     CreatedDateTime=None, SFTagMappingList=[],
                     rationPriceType={'last': '5', 'average': '2'}[job['valuation']], items=[])
        for code, line in lines.items():
            # New unlinked transfer. The form omits originalStockFlowId and preserves zero amounts.
            price = cost(line)
            order['items'].append(dict(barcode=code, quantity=str(line['quantity']), buyPrice=str(price),
                                       ItemAmount=str(amount(line['quantity'], price)), missingSpecifiedRationPrice=False,
                                       productUnitExchange=base_unit(left[code]), productBatchDropItems=[], remark=''))
        if not ctx.apply:
            return dict(lines=len(lines), stage='submit_only', valuation=job['valuation'])

        def created(reply):
            records, _, _ = independent(ctx, lambda c: listing(c, source),
                lambda c: check_stock(c, left, lines, 0), lambda c: check_stock(c, right, lines, 0))
            oid = single([i for i, r in records.items() if ctx.key in r['备注']
                          and r['attrs']['data-typenumber'] == '13'], 'OUTBOUND_LOOKUP')
            out, inbound = paired(ctx, source, destination, oid, lines, left, right)
            require(str(out['uid']) == uid and not out['confirmed'] and ctx.key in out['remarks']
                    and str(out['stockFlowExt']['rationPriceType']) == order['rationPriceType'], 'OUTBOUND_STATE')
            return state(out, inbound)

        return ctx.write(action, ctx.parent, dict(stockOrderJson=encode(order), updateOriginalStockFlowId=True,
                         checkSpecifiedRationPrice=True, sceneId=''), created, outUid=uid)

    oid = identity(job['outId'])
    out, inbound = paired(ctx, source, destination, oid, lines, left, right)
    if action == 'transfer.inspect':
        return state(out, inbound)
    require(positive(out['uid']) == identity(job['outUid']) and out['orderNumber'] == string(job['number']),
            'OUTBOUND_IDENTITY')
    dispatch = action == 'transfer.dispatch'
    if dispatch:
        require(not out['confirmed'] and inbound is None, 'ALREADY_DISPATCHED')
        form = dict(stockFlowOutId=oid)
    else:
        require(inbound and positive(inbound['id']) == identity(job['inId'])
                and not inbound['confirmed'], 'INBOUND_IDENTITY_OR_RECEIVED')
        form = dict(stockFlowId=job['inId'])
    if not ctx.apply:
        return dict(state(out, inbound), quantities={code: line['quantity'] for code, line in lines.items()})
    require(paired(ctx, source, destination, oid, lines, left, right) == (out, inbound), 'CONCURRENT_CHANGE')

    def verified(reply):
        current, arrived = paired(ctx, source, destination, oid, lines, left, right)
        require(positive(current['uid']) == job['outUid'] and current['orderNumber'] == job['number']
                and current['confirmed'] == 1 and arrived
                and arrived['confirmed'] == int(not dispatch), 'TRANSFER_STATE')
        if not dispatch:
            require(positive(arrived['id']) == job['inId'], 'INBOUND_CHANGED')
        checks = [
            lambda c: check_ledger(c, left, lines, -1, current),
            lambda c: check_stock(c, left, lines, -1 if dispatch else 0),
            lambda c: check_stock(c, right, lines, 0 if dispatch else 1)]
        if not dispatch:
            checks.append(lambda c: check_ledger(c, right, lines, 1, arrived, current))
        sn, _, _, *receipts = independent(ctx, *checks)
        require(dispatch or receipts == [sn], 'TRANSFER_DOCUMENT')
        return dict(state(current, arrived), flowNumber=sn)

    return ctx.write(action, ctx.parent, form, verified, outId=oid,
                     stock={code: str(p['stock']) for code, p in (left if dispatch else right).items()})
