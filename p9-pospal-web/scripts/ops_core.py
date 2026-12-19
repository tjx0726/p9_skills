"""Shared PosPal job validation, scoped HTTP and one-shot write receipts."""
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from types import SimpleNamespace
import urllib.parse
from zoneinfo import ZoneInfo

from price_schedule import require
from product_variants import positive
from query_products import (QueryError, _ChainTarget, _OwnerQuerySession, _store_config, _unique_keys, borrow_reader,
                            resolve_credentials)

BASE_INFO = '/CustomerReport/UpdateCustomerBaseInfo'
WRITES = {
    'product.create': '/Product/SaveProduct',
    'product.update': '/Product/SaveProduct',
    'product.copy': '/Product/CopyNewProductsToStores',
    'price.create': '/Product/SaveProductPriceSchedule',
    'purchase.create': '/ProductPurchase/CreateProductPurchase',
    'purchase.confirm': '/ProductPurchase/AuditProductPurchase',
    'purchase.receive': '/ProductPurchase/CreateStockFlowIn',
    'transfer.create': '/StockFlow/CreateStockFlowOut',
    'transfer.dispatch': '/StockFlow/ConfirmStockFlowOutAndCreateStockFlowIn',
    'transfer.receive': '/StockFlow/ConfirmStockFlowIn',
    'member.create': '/Customer/SaveCustomer',
    'member.update': BASE_INFO,
    'member.contact': '/Customer/SaveCustomer',
    'member.initialize': BASE_INFO,
    'member.delete': '/Customer/DeleteCustomer',
}


def now():
    return datetime.now(ZoneInfo('Europe/London'))


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))


def decode(raw):
    return json.loads(raw, object_pairs_hook=_unique_keys)


def shape(value, required, optional=''):
    keys = set(required.split())
    require(isinstance(value, dict) and keys <= value.keys() <= keys | set(optional.split()), 'JOB_FIELDS')


def string(value, limit=120, empty=False):
    require(isinstance(value, str) and len(value) <= limit and (empty or value.strip())
            and value == value.strip() and not re.search(r'[\x00-\x08\x0b-\x1f]', value), 'TEXT_INPUT')
    return value


def decimal(value):
    require(re.fullmatch(r'-?[0-9]{1,12}(?:\.[0-9]{1,8})?', str(value)), 'NUMBER_INPUT')
    return Decimal(str(value))


def identity(value):
    require(isinstance(value, str), 'STRING_ID_REQUIRED')
    return positive(value)


def single(rows, code):
    require(len(rows) == 1, code)
    return rows[0]


def variable(text, name):
    matches = list(re.finditer(r'\b' + re.escape(name) + r'\s*=\s*(?=[\[{])', text))
    start = single(matches, 'FORM_VARIABLE').end()
    return json.JSONDecoder(object_pairs_hook=_unique_keys).raw_decode(text[start:])[0]


class Form(HTMLParser):
    """Parse native input values and row metadata without evaluating any JS."""

    def __init__(self, text):
        super().__init__()
        self.tags, self.rows, self.headings = [], [], []
        self.cell = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag in ('input', 'tr') or 'id' in attr:
            require(len(attrs) == len(attr), 'DUPLICATE_ATTRIBUTE')
        self.tags.append(attr)
        if tag == 'tr':
            self.rows.append((attr, []))
        if tag in ('td', 'th'):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            value = ' '.join(''.join(self.cell).split())
            if tag == 'th':
                self.headings.append(value)
            elif self.rows:
                self.rows[-1][1].append(value)
            self.cell = None

    def field(self, name):
        return single([a for a in self.tags if a.get('id') == name], 'FORM_FIELD')


class ProductReader(_ChainTarget):
    """An isolated, store-bound connection with no login or mutation route."""

    GET = set()
    POST = {'/Product/LoadProductSummary', '/Product/LoadProductsByPage', '/Product/FindProduct'}

    def post(self, path, form):
        require(str(form.get('userId', self.user_id)) == self.user_id, 'STORE_SCOPE')
        return self.request(path, form)


def product_reads(parent, tasks, lookup):
    """Perform independent product reads only. Preserve order and fail the entire plan on drift."""
    if len(tasks) < 2 or not hasattr(parent, 'visible_stores') or getattr(parent, 'jar', None) is None:
        return [lookup(parent, store, arg) for store, arg in tasks]
    groups = {}
    for index, (store, arg) in enumerate(tasks):
        groups.setdefault(store, []).append((index, arg))
    lanes = max(1, 3 // len(groups))
    work = [(store, jobs[i::lanes]) for store, jobs in groups.items() for i in range(min(lanes, len(jobs)))]

    def read_group(group):
        store, chunk = group
        with borrow_reader(parent, ProductReader, store, parent.visible_stores) as reader:
            return [(index, lookup(reader, store, arg)) for index, arg in chunk]

    ordered = [None] * len(tasks)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for rows in pool.map(read_group, work):
            for index, value in rows:
                ordered[index] = value
    return ordered


class OperationsSession(_OwnerQuerySession):
    GET = _OwnerQuerySession.GET | {
        '/ProductPurchase/AddNewProductPurchase', '/StockFlow/StockFlowOut',
        '/Product/ProductPriceScheduleOrder',
        '/Customer/Manage', '/CustomerReport/CustomerDetail', '/Customer/CustomerBaseSetting'}
    POST = _OwnerQuerySession.POST | {
        '/Product/LoadProductPriceScheduleList', '/Product/FindProductPriceSchedule',
        '/Customer/FindCustomer', '/Customer/LoadCustomerSummary',
        '/ProductPurchase/FindProductPurchaseWithItems', '/ProductPurchase/LoadProductPurchaseSummary',
        '/ProductPurchase/LoadProductPurchaseByPage', '/StockFlow/LoadUserProcessSetting',
        '/StockFlow/LoadStockFlowSummary', '/StockFlow/LoadStockFlowByPage',
        '/StockFlow/LoadStockFlowJson', '/Inventory/LoadStockChangeHistory'}

    def _encode_body(self, relative, form, headers):
        if relative == BASE_INFO:
            headers.update({'Content-Type': 'application/json; charset=UTF-8', 'Origin': self.origin,
                            'X-Requested-With': 'XMLHttpRequest',
                            'Referer': self.origin + '/CustomerReport/CustomerDetail?' +
                            urllib.parse.urlencode({'number': form['customer']['number']})})
            return encode(form).encode()
        return super()._encode_body(relative, form, headers)

    def post(self, path, form):
        result = self.request(path, form)
        require(isinstance(result, dict) and result.get('successed') is True, 'READ_CONTRACT')
        return result

    def submit(self, action, form):
        # Enable exactly one literal route, only for the duration of this call.
        path = WRITES[action]
        self.POST = type(self).POST | {path}
        try:
            return self.request(path, form)
        finally:
            del self.POST


class ReadLane(_ChainTarget):
    """Additional connections carry the verified parent identity and cannot sign in or write."""
    GET = OperationsSession.GET - _OwnerQuerySession.GET
    POST = OperationsSession.POST - {'/account/SignIn'}

    def post(self, path, form):
        require('userId' not in form or str(form['userId']) in self._visible, 'STORE_SCOPE')
        result = self.request(path, form)
        require(isinstance(result, dict) and result.get('successed') is True, 'READ_CONTRACT')
        return result


def independent(ctx, *reads):
    """Run independent reads, in order of results. Nested reads stay on their own connection."""
    owner = ctx.read
    if len(reads) < 2 or not hasattr(owner, 'visible_stores') or getattr(owner, 'jar', None) is None:
        return [read(ctx) for read in reads]

    def worker(read):
        with borrow_reader(owner, ReadLane, ctx.parent, owner.visible_stores) as lane:
            view = SimpleNamespace(job=ctx.job, key=ctx.key, parent=ctx.parent, read=lane)
            return read(view)

    with ThreadPoolExecutor(max_workers=min(4, len(reads) - 1)) as pool:
        jobs = [pool.submit(worker, read) for read in reads[1:]]
        first = reads[0](ctx)
        return [first] + [job.result() for job in jobs]


def outside_package(path):
    path = Path(path)
    require(not path.resolve().is_relative_to(Path(__file__).resolve().parents[2]), 'PRIVATE_LOCATION')
    return path


def create_private(path, obj):
    path = outside_package(path)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
        stream.write(encode(obj) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


class Context:
    """One invocation, one reviewed job. Cache sessions by verified actor."""

    def __init__(self, job, project, apply=False):
        self.project = Path(project).resolve()
        config = self.project / '.pospal-stores.json'
        stores = decode(config.read_text(encoding='utf-8-sig'))['stores']
        self.origin, self.stores, login = _store_config(config, list(stores))
        require(login, 'SHARED_LOGIN_REQUIRED')
        self.block, self.parent = login
        self.sessions = {}
        self.job, self.apply = job, apply
        self.action = job['action']
        self.key = job.get('key', '')
        self.log = None
        if self.action in WRITES:
            require(re.fullmatch(r'[A-Za-z0-9_-]{8,64}', self.key), 'JOB_KEY')
            self.path = outside_package(self.project / '.pospal-operations' / (self.key + '.jsonl'))
            self.fingerprint = hashlib.sha256(encode([self.origin, self.stores, job]).encode()).hexdigest()
            if self.path.exists():
                with self.path.open() as f:
                    first = decode(f.readline())
                require(first.get('fingerprint') == self.fingerprint, 'KEY_ALREADY_USED')
                if apply:
                    raise QueryError('JOURNAL_EXISTS_READ_ONLY_RECONCILIATION_REQUIRED')
        else:
            require(not apply and 'key' not in job, 'READ_ONLY_JOB')

    def close(self):
        for session in self.sessions.values():
            session.close()

    def store(self, name):
        require(name in self.stores, 'STORE_ALIAS')
        return self.stores[name]

    def _verify(self, session):
        if session.user_id == self.parent:
            visible = session.parent_scope(self.stores)
            require(visible == set(self.stores.values()), 'STORE_SCOPE')
            session.visible_stores = visible
        else:
            session.confirm_store()

    def actor(self, store):
        if store not in self.sessions:
            block = self.block if store == self.parent else single(
                [k for k, v in self.stores.items() if v == store], 'STORE_SCOPE')
            session = OperationsSession(self.origin, store, keep_alive=True)
            try:
                session.login(resolve_credentials(block, self.project))
                self._verify(session)
            except BaseException:
                session.close()
                raise
            self.sessions[store] = session
        return self.sessions[store]

    @property
    def read(self):
        return self.actor(self.parent)

    def record(self, state, **details):
        entry = dict(time=now().isoformat(), state=state, **details)
        if self.log is None:
            directory = self.path.parent
            directory.mkdir(mode=0o700, exist_ok=True)
            require(not directory.is_symlink() and directory.stat().st_mode & 0o077 == 0, 'PRIVATE_DIRECTORY')
            try:
                create_private(self.path, dict(entry, fingerprint=self.fingerprint, action=self.action))
            except FileExistsError:
                raise QueryError('JOURNAL_EXISTS_READ_ONLY_RECONCILIATION_REQUIRED') from None
            self.log = self.path
        else:
            with self.log.open('a') as f:
                f.write(encode(entry) + '\n')
                f.flush()
                os.fsync(f.fileno())

    def write(self, action, store, form, verify, **evidence):
        """Record intent before sending. Even a lost reply triggers independent reads."""
        require(self.apply and (action == self.action or
                (self.action, action) == ('member.create', 'member.initialize')), 'WRITE_SCOPE')
        actor = self.actor(store)
        self._verify(actor)
        self.record('submitted', step=action, **evidence)
        ack = None
        try:
            ack = actor.submit(action, form)
            require(isinstance(ack, dict) and (ack.get('successed') is True
                    or ack.get('result', {}).get('successed') is True), 'OUTCOME_UNKNOWN')
        except Exception:
            self.record('response_uncertain', step=action)
            ack = {}
        else:
            ids = {k: positive(ack[k]) for k in ('ruleId', 'purchaseId', 'sfId', 'productUid')
                   if re.fullmatch(r'[1-9]\d*', str(ack.get(k)))}
            self.record('acknowledged', step=action, **ids)
        try:
            result = verify(ack)
        except Exception:
            self.record('unresolved', step=action)
            raise
        self.record('verified', step=action)
        return dict(result, verified=True, responseUncertain=not bool(ack))
