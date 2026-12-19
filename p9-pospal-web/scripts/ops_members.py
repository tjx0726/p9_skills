"""Private exact-number member operations. No recharge, point or entitlement writes."""
from copy import deepcopy
from datetime import date
import urllib.parse

from ops_core import Form, decimal, decode, encode, identity, independent, now, shape, single, string, variable
from product_variants import positive, require

GAMES = ('pokemon', 'magic', 'yugioh', 'fab', 'elestrals', 'gundam', 'riftbound', 'digimon')
ZERO = ''.join(k + '=0;' for k in GAMES)
PATTERN = '^' + ''.join(k + '=[01];' for k in GAMES) + '$'
BASE = ('number', 'email', 'address', 'remarks', 'qq', 'birthday', 'lunarYear', 'lunarMonthDay')
PROFILE = ('name', 'tel', 'enable', 'discount', 'customerCategoryUid', 'expiryDate',
           'createdDate', 'userId', 'id', 'uid', 'point', 'money', 'giftMoney', 'credit',
           'createUserId', 'guiderUid', 'departmentTagUid', 'subsidyAmount')
VISIBLE = set(BASE + PROFILE)


def definition(ctx):
    response = ctx.read.request('/Customer/CustomerBaseSetting')
    rows = response if isinstance(response, list) else variable(response, 'customerArchives')
    found = []
    for row in rows:
        value = row.get('attributeValue', '')
        if isinstance(value, str) and value.lstrip().startswith('{'):
            title = decode(value)
            if title.get('title') == 'Games':
                found.append((row, title))
    row, title = single(found, 'GAMES_DEFINITION')
    schema = title['schema']
    require(str(row['userId']) == ctx.parent and str(row['groupType']) == str(row['attributeDataType']) == '0'
            and schema['type'] == 'string' and schema['minLength'] == schema['maxLength'] == 76
            and schema['pattern'] == PATTERN and string(row['attributeKey']) and positive(row['uid']),
            'GAMES_SCHEMA')
    return row


def archives(ctx, number):
    response = ctx.read.request('/CustomerReport/CustomerDetail?' + urllib.parse.urlencode({'number': number}))
    form = Form(response)
    values = {key: decode(form.field(key)['value']) for key in ('baseCustomerArchives', 'privateCustomerArchives')}
    require(all(isinstance(v, list) for v in values.values()), 'ARCHIVE_SCHEMA')
    return values


def customer(ctx, store, number, expected=None):
    obj = ctx.read.post('/Customer/FindCustomer', {'number': number})['customer']
    require(obj['number'] == number and positive(obj['userId']) == store and positive(obj['id'])
            and positive(obj['uid']), 'MEMBER_IDENTITY')
    if expected:
        require(positive(obj['uid']) == expected, 'MEMBER_UID')
    return obj


def absent(ctx, number):
    # Include disabled and expired records across all sharing stores. Ambiguity blocks mutation.
    def check(c, kind):
        result = c.read.post('/Customer/LoadCustomerSummary', dict(createUserId='', categoryUid='',
                               tagUid='', guiderUid='', type=kind, keyword=number))
        require(type(result['totalRecord']) is int and result['totalRecord'] == 0, 'MEMBER_MATCH_OR_AMBIGUITY')
    independent(ctx, *(lambda c, k=k: check(c, k) for k in (1, 0, 2)))


def base_projection(c):
    ext = c.get('customerExt') or {}
    return {**{k: c.get(k) for k in BASE},
            'customerExt': {k: ext.get(k) for k in ('sex', 'lastBirthdayType')}}


def protected(c):
    return {**{k: c.get(k) for k in PROFILE}, **base_projection(c)}


def category(ctx, uid):
    rows = variable(ctx.read.request('/Customer/Manage'), 'categorys')
    return single([r for r in rows if str(r['uid']) == str(r['txtUid']) == uid and str(r['enable']) == '1'
                   and str(r['userId']) == ctx.parent and str(r['discountType']) == '0'], 'MEMBER_CATEGORY')


def save_card(obj, before):
    return dict(customerJson=encode(obj), originalMoney=before.get('money', 0), originalPoint=before.get('point', 0))


def edits(values, allowed):
    shape(values, '', allowed)
    require(values, 'EMPTY_CHANGE')
    for key, value in values.items():
        string(value, 500 if key in ('remarks', 'address') else 120, key != 'name')
        if key == 'birthday':
            require(date.fromisoformat(value).isoformat() == value and date.fromisoformat(value) <= now().date(),
                    'BIRTHDAY')
        if key == 'email' and value:
            require(value.count('@') == 1 and ' ' not in value and all(value.split('@')), 'EMAIL_INPUT')
    return values


def contact(ctx, c, values):
    """Use the edit form for name/telephone only on ordinary individual cards."""
    require(not c.get('password') and not c.get('customerForSupply') and not c.get('departmentTagUid')
            and not c.get('CustomerTicketingIdCards') and not c.get('customerTicketingIdCards')
            and str(c['credit']) == '0' and not (c.get('customerExt') or {}).get('isVip')
            and not c.get('lunarMonthDay'), 'SPECIAL_MEMBER')
    tier = category(ctx, positive(c['customerCategoryUid']))
    obj = {k: c[k] for k in ('id', 'number', 'name', 'enable', 'discount', 'money', 'point', 'createdDate',
                             'credit', 'customerCategoryUid')}
    for k in ('giftMoney', 'tel', 'birthday', 'expiryDate', 'qq', 'remarks', 'email', 'subsidyAmount'):
        if k in c:
            obj[k] = c[k]
    obj.update(categoryName=tier['name'], departmentTagUid='', departmentTagName='-',
               customerExt={'sex': (c.get('customerExt') or {}).get('sex')}, **values)
    return save_card(obj, c)


def edit(ctx, store, before, action, changes=None):
    number, uid = before['number'], positive(before['uid'])
    prior = archives(ctx, number)
    wanted = deepcopy(prior)
    expected = protected(before)
    original_definition = None
    updates = []
    if action == 'member.initialize':
        original_definition = definition(ctx)
        row = single([r for r in wanted['baseCustomerArchives']
                      if r['AttributeKey'] == original_definition['attributeKey']], 'ARCHIVE_BINDING')
        require(row['AttributeValue'] == original_definition['attributeValue']
                and str(row['GroupType']) == str(row['AttributeDataType']) == '0', 'ARCHIVE_BINDING')
        if row.get('CustomerValue') == ZERO:
            return dict(changed=False, initialized=True, verified=True)
        require(row.get('CustomerValue') in (None, ''), 'GAMES_ALREADY_SET')
        row['CustomerValue'] = ZERO
        updates.append({k: row[k] for k in ('AttributeKey', 'AttributeValue', 'CustomerValue')})
    else:
        allowed = 'name tel' if action == 'member.contact' else 'remarks email address qq birthday'
        expected.update(edits(changes, allowed))
        require(expected != protected(before), 'NO_CHANGE')
        if 'birthday' in changes:
            require(not before.get('lunarMonthDay') and
                    (before.get('customerExt') or {}).get('lastBirthdayType') in (0, '0'), 'BIRTHDAY_TYPE')
    if action == 'member.contact':
        form = contact(ctx, before, changes)
    else:
        form = dict(customer=base_projection(expected), updateAttributes=updates)
    if not ctx.apply:
        return dict(fields=sorted(changes or ['Games']))

    def check(target, target_archives):
        current, rows, *definitions = independent(ctx, lambda c: customer(c, store, number, uid),
            lambda c: archives(c, number), *([definition] if original_definition else []))
        require(protected(current) == target and rows == target_archives, 'MEMBER_READBACK')
        if original_definition:
            require(definitions == [original_definition], 'DEFINITION_CHANGED')

    def verify(reply):
        check(expected, wanted)
        return dict(changed=True, initialized=bool(updates))

    ctx.actor(store)
    check(protected(before), prior)
    return ctx.write(action, store, form, verify)


def create(ctx, store, number):
    job = ctx.job
    shape(job, 'action key store number categoryUid profile')
    profile = edits(job['profile'], 'name tel email birthday remarks')
    require('name' in profile, 'MEMBER_NAME')
    uid = identity(job['categoryUid'])
    _, tier, _ = independent(ctx, lambda c: absent(c, number), lambda c: category(c, uid), definition)
    if profile.get('tel') and profile['tel'] != number:
        absent(ctx, profile['tel'])
    obj = dict(id=0, enable=1, number=number, customerCategoryUid=job['categoryUid'],
               categoryName=tier['name'], discount=tier['discount'], money='0', point='0', tel='',
               birthday='', createdDate=now().date().isoformat(), expiryDate='', credit=0, qq='',
               email='', remarks='', departmentTagUid='', departmentTagName='-', subsidyAmount='',
               customerExt={'sex': None}, CustomerTicketingIdCards=[])
    obj.update(profile)
    if not ctx.apply:
        return dict(fields=sorted(profile), initializesGames=True)

    created = None
    def verify(reply):
        nonlocal created
        c = created = customer(ctx, store, number)
        require(all(c.get(k) == v for k, v in profile.items()) and str(c['enable']) == '1'
                and str(c['customerCategoryUid']) == job['categoryUid']
                and decimal(c['discount']) == decimal(tier['discount']) and
                decimal(c['money']) == decimal(c['point']) == decimal(c.get('giftMoney') or 0) == 0,
                'MEMBER_CREATION')
        return dict(created=True)

    ctx.actor(store)
    result = ctx.write('member.create', store, save_card(obj, {}), verify)
    result['games'] = edit(ctx, store, created, 'member.initialize')
    return result


def remove(ctx, store, before):
    job = ctx.job
    shape(job, 'action key store number uid id review')
    shape(job['review'], 'sharedScope noCoupons noCountCards historyChecked numberRetired')
    require(all(v is True for v in job['review'].values()) and identity(job['id']) == positive(before['id']),
            'DELETE_REVIEW')
    require(decimal(before['money']) == decimal(before['point']) == 0 and str(before['credit']) == '0'
            and all(decimal(before.get(k) or 0) == 0 for k in
                    ('giftMoney', 'subsidyAmount', 'debt', 'couponCount', 'remainingCount', 'couponCodeNum',
                     'passProductNum', 'shoppingCardNum', 'PrivilegeCardNum', 'giftPackageCount')), 'MEMBER_RIGHTS')
    if not ctx.apply:
        return dict(deleteOne=True, numberReusable=False)

    def verify(reply):
        absent(ctx, before['number'])
        require(reply, 'DELETE_UNACKNOWLEDGED')
        return dict(deleted=True)

    ctx.actor(store)
    require(before == customer(ctx, store, before['number'], job['uid']), 'CONCURRENT_CHANGE')
    return ctx.write(ctx.action, store, {'number': before['number']}, verify)


def member(ctx):
    job = ctx.job
    store, number = ctx.store(job['store']), string(job['number'], 64)
    if ctx.action == 'member.create':
        return create(ctx, store, number)
    if ctx.action == 'member.get':
        shape(job, 'action store number fields')
        fields = job['fields']
        require(isinstance(fields, list) and fields and set(fields) <= VISIBLE, 'MEMBER_FIELDS')
        c = customer(ctx, store, number)
        return {k: (str(c[k]) if c.get(k) is not None and k in ('id', 'uid', 'userId', 'customerCategoryUid')
                    else c.get(k)) for k in fields}
    c = customer(ctx, store, number, identity(job['uid']))
    if ctx.action == 'member.delete':
        return remove(ctx, store, c)
    shape(job, 'action key store number uid' + ('' if ctx.action == 'member.initialize' else ' set'))
    return edit(ctx, store, c, ctx.action, job.get('set'))
