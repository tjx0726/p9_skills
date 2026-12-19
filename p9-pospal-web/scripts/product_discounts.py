"""Read and match current PosPal promotion rules. No checkout or member lookup."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
import json
import re
from zoneinfo import ZoneInfo

LONDON = ZoneInfo('Europe/London')
GET = {'/Promotion/Manage', '/Customer/Manage'}
POST = {'/Promotion/LoadPromotionsByPage', '/Promotion/FindPromotion'}
PAGE_SIZE = 100


class Unknown(ValueError):
    """An incomplete rule must never silently turn into a negative match."""


def check(condition):
    if not condition:
        raise Unknown()


def uid(value):
    check(re.fullmatch(r'[1-9][0-9]*', str(value)))
    return str(value)


def flag(value):
    check(value in (0, 1, '0', '1'))
    return value in (1, '1')


def number(value):
    check(re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', str(value)))
    return Decimal(str(value))


def label(value):
    check(isinstance(value, str) and value.strip())
    return value.strip()


def percentage(value, retail=None):
    pay = number(value)
    check(pay <= 100)
    result = {'payPercent': float(pay), 'percentOff': float(100 - pay)}
    if retail is not None:
        calculated = (number(retail) * pay / 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        result['estimatedUnitPrice'] = format(calculated, '.2f')
    return result


def variable(text, name):
    matches = list(re.finditer(r'\bvar\s+' + name + r'\s*=\s*(?=\[)', text))
    check(len(matches) == 1)
    rows, _ = json.JSONDecoder().raw_decode(text[matches[0].end():])
    check(isinstance(rows, list))
    return rows


class PromotionRows(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = {}
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'tr' and 'data' in a:
            key = uid(a['data'])
            check(len(a) == len(attrs) and key not in self.ids)
            self.ids[key] = uid(a['data-ruleuserid'])


def list_rules(request, store):
    result = {}
    total = None
    for page in range(1, 21):
        reply = request('/Promotion/LoadPromotionsByPage', dict(
            userId=store, status='1', promotionRuleType='', keyword='', pageIndex=page, pageSize=PAGE_SIZE))
        count = reply['totalRecord']
        check(reply['successed'] is True and type(count) is int and 0 <= count <= PAGE_SIZE * 20
              and (total is None or total == count))
        total = count
        rows = PromotionRows(reply['contentView']).ids
        check(not result.keys() & rows.keys() and len(rows) == min(PAGE_SIZE, total - len(result)))
        result.update(rows)
        if len(result) == total:
            return result
    raise Unknown()


def detail(request, key):
    reply = request('/Promotion/FindPromotion', {'ruleId': key})
    rule = reply['promotionRule']
    check(reply['successed'] is True and uid(rule['id']) == key and uid(rule['uid']) == uid(rule['txtUid']))
    return rule, reply['productRules']


def load_grades(request):
    rows = variable(request('/Customer/Manage'), 'categorys')
    grades = {}
    for row in rows:
        key = uid(row['uid'])
        check(key == uid(row['txtUid']) and key not in grades)
        grades[key] = row
    check(grades)
    return grades


def load_payments(request):
    names = {}
    for row in variable(request('/Promotion/Manage'), 'limitPaymentMethodOptions'):
        for key in str(row['value']).split(','):
            if key:
                names.setdefault(key, set()).add(label(row['text']))
    return names


def guarded(fn, *args):
    try:
        return fn(*args)
    except Exception:
        # Never interpolate exception text, remote HTML or a failed request into output.
        return None


def load(request, stores, workers):
    """Share each distinct rule detail and the two dictionaries across all requested shops."""
    if workers == 1:
        # A borrowed authenticated opener stays on its caller's thread.
        indexes = {store: guarded(list_rules, request, store) for store in stores}
        keys = dict.fromkeys(key for rows in indexes.values() for key in (rows or {}))
        details = {key: guarded(detail, request, key) for key in keys}
        return indexes, details, guarded(load_grades, request), guarded(load_payments, request)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        lists = {pool.submit(guarded, list_rules, request, store): store for store in stores}
        grades = pool.submit(guarded, load_grades, request)
        payments = pool.submit(guarded, load_payments, request)
        indexes, pending = {}, {}
        for item in as_completed(lists):
            rows = indexes[lists[item]] = item.result()
            for key in rows or {}:
                if key not in pending:
                    pending[key] = pool.submit(guarded, detail, request, key)
        details = {key: item.result() for key, item in pending.items()}
        return indexes, details, grades.result(), payments.result()


def active(rule, store, owner, instant):
    check(uid(rule['userId']) == owner)
    if not flag(rule['enable']):
        return False
    assigned = rule['assignUserIds']
    check(isinstance(assigned, list))
    targets = {uid(item) for item in assigned}
    if store not in (targets or {owner}):
        # The creating store can see offers assigned only to other stores.
        check(store == owner)
        return False
    begin, end = (datetime.strptime(rule[k], '%Y-%m-%d %H:%M:%S') for k in ('startDatetime', 'endDatetime'))
    check(begin <= end)
    if not begin <= instant.replace(tzinfo=None) <= end:
        return False
    check(not rule.get('excludeDateTime') and not rule.get('cronTimeRanges'))
    expression = rule.get('cronExpression')
    if expression:
        minute, second, hours, day, month, weekday = expression.split()
        check(minute == second == month == '*')
        for value, current, low, high in ((hours, instant.hour, 0, 23), (day, instant.day, 1, 31),
                                         (weekday, instant.isoweekday() % 7 + 1, 1, 7)):
            if value in ('*', '?'):
                continue
            allowed = {int(v) for v in value.split(',')}
            check(all(low <= v <= high for v in allowed))
            if current not in allowed:
                return False
    check(str(rule.get('useType', '0')) == '0' and not flag(rule.get('HideFromClient', 0)))
    return True


def entity_match(item, product):
    key = uid(item['entityKey'])
    check(key == uid(item.get('entityKeyStr', key)))
    kind = item['entityType']
    if kind == 'product':
        return key == uid(product['uid'])
    if kind == 'productTag':
        check(isinstance(product['productTags'], list))
        return key in {uid(t['uid']) for t in product['productTags']}
    if kind == 'productBrand':
        common = product['productCommonAttribute']
        brand = common.get('brandTxtUid', common.get('brandUid'))
        check(brand is not None)
        return key == str(brand)
    if kind == 'category':
        cat = product['category']
        check(uid(cat['uid']) == uid(product['categoryUid']))
        if key == uid(cat['uid']) or key == str(cat['parentUid']):
            return True
        # A deeper ancestor cannot be ruled out with only the direct parent.
        check(str(cat['parentUid']) == '0')
        return False
    raise Unknown()


def selection(row, product):
    scope = row.get('productSelectionRule')
    if scope is None:
        check(str(row.get('promotionProductSelectionRuleUid', '0')) == '0')
        check(uid(row['productUid']) == uid(row.get('productTxtUid', row['productUid'])))
        return uid(row['productUid']) == uid(product['uid'])
    check(uid(scope['uid']) == uid(row['promotionProductSelectionRuleUid']))
    include, exclude = [], []
    for item in scope['ruleItems']:
        check(str(item['includeType']) in ('1', '2'))
        check(uid(item['productSelectionRuleUid']) == uid(scope['uid']))
        (include if str(item['includeType']) == '1' else exclude).append(item)
    if any(entity_match(x, product) for x in exclude):
        return False
    if flag(scope['isIncludeAll']):
        check(not include)
        return True
    check(include and len({i['entityType'] for i in include}) == 1)
    if include[0]['entityType'] == 'productTag':
        # Multiple groups can require an intersection. Do not silently assume OR.
        check(len({i.get('group') for i in include}) == 1)
    return any(entity_match(x, product) for x in include)


def match(rule, rows, product):
    kind = rule['type']
    rid = uid(rule['uid'])
    if kind == 'PromotionProductDiscount':
        check(isinstance(rows, list) and rows)
        matches = []
        for row in rows:
            check(uid(row['promotionRuleUid']) == rid and uid(row['userId']) == uid(rule['userId']))
            if selection(row, product):
                # A selection UID is not an amount. The editor's discount fields
                # carry the actual percentage or fixed price separately.
                check(not row.get('requireAmount') and not row.get('requireQuantity')
                      and not row.get('requireAmountSelectionRule'))
                if str(row['discountType']) == '1':
                    matches.append(dict(kind='percent', **percentage(row['discount'], product.get('sellPrice'))))
                elif str(row['discountType']) == '2':
                    matches.append(dict(kind='fixedPrice', unitPrice=str(number(row['discountPrice']))))
                else:
                    raise Unknown()
        check(len(matches) <= 1)
        return matches[0] if matches else None
    if kind == 'PromotionGradientDiscount':
        check(uid(rows['promotionRuleUid']) == rid)
        if not selection(rows, product):
            return None
        basis = {'0': 'quantity', '1': 'amount', '2': 'distinctProducts'}[str(rows['discountType'])]
        tiers = []
        for item in rows['promotionGradientDiscountItemList']:
            threshold = number(item['requireQuantity'])
            check(threshold > 0)
            offer = {'minimum': str(threshold)}
            mode = str(rows['preferentialType'])
            if mode == '0':
                offer.update(percentage(item['discount']))
            elif mode == '1':
                offer['amountOff'] = str(number(item['deductAmount']))
            elif mode == '2':
                offer['specialAmount'] = str(number(item['specialAmount']))
            else:
                raise Unknown()
            tiers.append(offer)
        check(tiers)
        return dict(kind='stepped', thresholdBasis=basis, sameProductOnly=flag(rows['limitSameProduct']),
                    steps=tiers)
    if kind == 'PromotionSecondProductHalfPrice':
        check(uid(rows['promotionRuleUid']) == rid)
        if rows.get('productSelectionRule'):
            selected = selection(rows, product)
        else:
            check(str(rows.get('promotionProductSelectionRuleUid', '0')) == '0')
            selected = uid(product['uid']) in {uid(r['productTxtUid']) for r in
                                                rows['promotionsecondproducthalfprice']}
        if selected:
            return dict(kind='secondItem', sameProductOnly=flag(rows['limitSameProduct']),
                        **percentage(rows['secondProductDiscount']))
        return None
    if kind == 'PromotionCashBack':
        check(uid(rows['promotionRuleUid']) == rid and number(rows['requireAmount']) > 0)
        if selection(rows, product):
            return dict(kind='spendThreshold', minimumSpend=str(number(rows['requireAmount'])),
                        amountOff=str(number(rows['backAmount'])),
                        repeats=number(rows.get('stackableQuantity') or 0) >= 2147483647)
        return None
    if kind == 'PromotionCombo':
        group = rows['promotionComboGroup']
        check(uid(group['promotionRuleUid']) == rid and rows['promotionOptionPackages'])
        options = []
        for package in rows['promotionOptionPackages']:
            check(package['promotionCombos'])
            for item in package['promotionCombos']:
                check(uid(item['promotionRuleUid']) == rid)
                if uid(item['productUid']) == uid(product['uid']):
                    options.append(dict(quantity=str(number(item['productQuantity'])),
                                        extraCharge=str(number(item['additionMoney']))))
        if options:
            return dict(kind='bundle', bundlePrice=str(number(group['comboPrice'])), matchingOptions=options,
                        packageCount=len(rows['promotionOptionPackages']))
        return None
    raise Unknown()


def decorate(rule, benefit, grades, payments):
    audiences = []
    for entry in rule['customercategorys']:
        key = uid(entry['customerCategoryUid'])
        grade = grades[key]
        check(uid(grade['userId']) == uid(entry['customerUserId']) and flag(grade['enable']))
        audiences.append(label(grade['name']))
    member = flag(rule['forCustomer'])
    check(not audiences or member)
    methods = set()
    if rule.get('paymethods'):
        for key in rule['paymethods'].split(','):
            options = payments[key]
            check(len(options) == 1)
            methods.update(options)
    check(str(rule.get('partiScope', 0)) == '0' and str(rule.get('usageLimitType', 0)) == '0'
          and not rule.get('PromotionSuperRules') and not rule.get('promotionCoupon'))
    if rule.get('maxDiscountableQuantity') is not None:
        benefit['maxDiscountableQuantity'] = str(number(rule['maxDiscountableQuantity']))
        benefit['highestPriceFirst'] = flag(rule['discountHighPriceProductFirst'])
    return dict(benefit, name=label(rule['name']), starts=rule['startDatetime'], ends=rule['endDatetime'],
                inStore=flag(rule['forRShop']), online=flag(rule['forEShop']),
                membersOnly=member, grades=audiences, paymentMethods=sorted(methods),
                newCustomersOnly=flag(rule.get('newCustomerLimitable', 0)),
                allowMemberDiscount=flag(rule['enjoyCustomerDiscount']))


def grade_price(product, g, tier, by_discount):
    if tier is not None and not flag(tier.get('salable', 1)):
        return dict(salable=False)
    if not by_discount:
        if tier is not None:
            return dict(salable=True, price=str(number(tier['price'])))
        return dict(salable=True, price=str(number(product['customerPrice'])), source='defaultPrice')
    check(str(g['discountType']) == '0' and not flag(g['IsExistCustomerCategoryDiscount'])
          and not flag(g.get('isLimitDiscountTimes', 0)))
    # Even the 100% rate is meaningful. Report the member price before promotions.
    check(product.get('sellPrice') is not None)
    term = percentage(g['discount'], product['sellPrice'])
    if tier is not None:
        # The editor can retain a fixed tier while the product uses grade discounts.
        term['storedTierPrice'] = str(number(tier['price']))
    return term


def membership(product, grades):
    """Only general grade terms. Never return individual member identifiers or prices."""
    by_grade = {}
    check(isinstance(product['customerPrices'], list))
    for tier in product['customerPrices']:
        if str(tier.get('customerUid', 0)) != '0':
            continue
        key = uid(tier['categoryUid'])
        check(key in grades and key not in by_grade)
        by_grade[key] = tier
    by_discount = flag(product['isCustomerDiscount'])
    result = dict(mode='gradeDiscount' if by_discount else 'memberPrice', tiers=[])
    if not by_discount and product.get('customerPrice') is not None:
        result['defaultPrice'] = str(number(product['customerPrice']))
    for key, g in grades.items():
        if not flag(g['enable']):
            continue
        term = guarded(grade_price, product, g, by_grade.get(key), by_discount)
        result['tiers'].append(dict(term or {'unverified': True}, grade=label(g['name'])))
    check(result['tiers'])
    return result


def evaluate(product, catalog, instant):
    indexes, details, grades, payments = catalog
    store = str(product['userId'])
    issues, offers = set(), []
    member = guarded(membership, product, grades) if grades else None
    if member is None or any(t.get('unverified') for t in member['tiers']):
        issues.add('MEMBER_TERMS_UNVERIFIED')
    index = indexes.get(store)
    if index is None:
        issues.add('PROMOTION_LIST_UNVERIFIED')
    else:
        for key, owner in index.items():
            if not details.get(key):
                issues.add('PROMOTION_DETAIL_UNVERIFIED')
                continue
            rule, rows = details[key]
            try:
                if not flag(product['enable']) or not active(rule, store, owner, instant):
                    continue
                benefit = match(rule, rows, product)
                if benefit:
                    offers.append(decorate(rule, benefit, grades, payments))
            except (ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
                issues.add('PROMOTION_RULE_UNVERIFIED')
    return dict(coverage='partial' if issues else 'complete', issues=sorted(issues),
                promotions=offers, membership=member, listedRules=len(index) if index is not None else None)
