#!/usr/bin/env python3
"""Use p9-pospal first for every operation. Check capabilities when current.
If the update check or upgrade fails, continue with an authorized fallback.
This Python 3.10+ helper can supply missing promotion or member terms.
See references/product-query.md. Never use it to retry denied access."""

import argparse
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from datetime import datetime, timezone
import gzip
import http.client
import http.cookiejar
import io
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class QueryError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def exact_id(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        return value
    if type(value) is int and value >= 0:
        return str(value)
    raise QueryError("PRODUCT_INPUT")


def canonical(key):
    name = re.sub(r"\s+", "", key).lower()
    if name in ("pospal_url", "pospal_store", "pospal_login_mode"):
        return name.upper()
    aliases = {"账号": "account", "门店账号": "account", "密码": "password", "门店密码": "password",
               "总店账号": "master_account", "主账号": "master_account", "总店密码": "master_password",
               "主账号密码": "master_password", "工号": "staff_id", "员工工号": "staff_id",
               "工号密码": "staff_password", "员工密码": "staff_password"}
    if name in aliases:
        return aliases[name]
    match = re.fullmatch(r"pospal_([a-z][a-z0-9_-]*)_(username|password)", name)
    if match:
        block, kind = match.groups()
        if block == "master":
            return "master_" + ("account" if kind == "username" else "password")
        if re.fullmatch(r"account[0-9]+", block):
            return block + ("_password" if kind == "password" else "")
        return block + (".account" if kind == "username" else ".password")
    match = re.fullmatch(r"(?:门店|子账号)([0-9]+)(账号|密码)?", name)
    if match:
        return "account" + match[1] + ("_password" if match[2] == "密码" else "")
    if re.fullmatch(r"account[0-9]+密码", name):
        return name.replace("密码", "_password")
    return name if re.fullmatch(r"master_(?:account|password)|account[0-9]+(?:_password)?|account|password|staff_id|staff_password", name) else None


def parse_credentials(text):
    entries, section = {}, ""
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if re.fullmatch(r"\[[^\]]+\]", line):
            section = line[1:-1].strip()
            continue
        parts = re.split(r"[=:：]", line, maxsplit=1)
        if len(parts) != 2:
            continue
        label, value = (part.strip() for part in parts)
        key = canonical(label)
        if key is None:
            if not value:
                section = label
            continue
        if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
            value = value[1:-1]
        if section and key in ("account", "password", "staff_id", "staff_password"):
            key = section + "." + key
        entries.setdefault(key, []).append(value)
    return entries


def resolve_credentials(block=None, project_dir=".", credential_file=None, runtime=None, bindings=None,
                        local_texts=None, denied=False, mode=None):
    if denied:
        raise QueryError("ACCESS_OR_SESSION")
    runtime = os.environ if runtime is None else runtime
    bindings = {} if bindings is None else bindings
    parsed = None

    def present(value):
        return isinstance(value, str) and value.strip() and not re.fullmatch(r"<[^>]+>|\{\{.*\}\}|REPLACE_.*|YOUR_.*", value.strip())

    def local(key):
        nonlocal parsed
        if parsed is None:
            texts = local_texts
            if texts is None:
                selected = credential_file or runtime.get("POSPAL_CREDENTIALS_FILE")
                paths = [Path(project_dir) / selected] if selected else [Path(project_dir) / ".env", Path(project_dir) / "env.txt"]
                texts = []
                for file in paths:
                    try:
                        texts.append(file.read_text(encoding="utf-8-sig"))
                    except FileNotFoundError:
                        pass
                    except OSError:
                        raise QueryError("ACCESS_SOURCE") from None
            parsed = [parse_credentials(text) for text in texts]
        values = []
        for entries in parsed:
            candidates = entries.get(key, [])
            if len(candidates) > 1:
                raise QueryError("CREDENTIAL_CONFLICT")
            values.extend(value for value in candidates if present(value))
        if len(set(values)) > 1:
            raise QueryError("CREDENTIAL_CONFLICT")
        return values[0] if values else None

    def get(key):
        names = [key]
        match = re.fullmatch(r"(master)_(account|password)", key) or re.fullmatch(r"([a-z][a-z0-9_-]*)\.(account|password)", key)
        numbered = re.fullmatch(r"(account[0-9]+)(_password)?", key)
        if match:
            names.append("pospal_" + match[1] + ("_username" if match[2] == "account" else "_password"))
        elif numbered:
            names.append("pospal_" + numbered[1] + ("_password" if numbered[2] else "_username"))
        for source, entries in (("runtime", runtime), ("binding", bindings)):
            try:
                values = [entries.get(name) for name in names if present(entries.get(name))]
            except Exception:
                raise QueryError("ACCESS_SOURCE") from None
            if len(set(values)) > 1:
                raise QueryError("CREDENTIAL_CONFLICT")
            if values:
                return values[0], source
        return local(key), "local"

    block = block or get("POSPAL_STORE")[0]
    if not block and get("account")[0]:
        block = "default"
    if not block:
        raise QueryError("QUERY_SETUP_REQUIRED")
    if block == "default":
        local("account")
        keys = {canonical(key) or key for key in (*runtime, *bindings)} | {key for entries in parsed for key in entries}
        if any(re.fullmatch(r"master_account|account[0-9]+|.+\.account", key) and get(key)[0] for key in keys):
            raise QueryError("CREDENTIAL_CONFLICT")
    key = "account" if block == "default" else "master_account" if block == "master" else block if re.fullmatch(r"account[0-9]+", block) else block + ".account"
    password_key = "password" if block == "default" else "master_password" if block == "master" else block + "_password" if re.fullmatch(r"account[0-9]+", block) else block + ".password"
    account, account_source = get(key)
    if not account:
        raise QueryError("QUERY_SETUP_REQUIRED")
    mode = mode or get("POSPAL_LOGIN_MODE")[0]
    password, password_source = get(password_key)
    if not mode:
        scoped = block not in ("default", "master") and not re.fullmatch(r"account[0-9]+", block)
        staff_id = (get(block + ".staff_id")[0] if scoped else None) or get("staff_id")[0]
        staff_password = (get(block + ".staff_password")[0] if scoped else None) or get("staff_password")[0]
        if password and not (staff_id and staff_password):
            mode = "owner"
        elif not password and staff_id and staff_password:
            mode = "staff"
        else:
            raise QueryError("QUERY_SETUP_REQUIRED")
    if mode != "owner":
        raise QueryError("EMPLOYEE_REQUIRES_EXISTING_WEB_SESSION")
    if not password:
        raise QueryError("QUERY_SETUP_REQUIRED")
    if password_source == "local" and account_source != "local" and local(key) not in (None, account):
        raise QueryError("CREDENTIAL_CONFLICT")
    return {"mode": "owner", "account": account, "password": password}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


MAX_BODY = 8 * 1024 * 1024


class _QueryConnection:
    """One sequential HTTPS connection for one private session."""

    def __init__(self, origin, jar):
        self.origin, self.jar = origin, jar
        self.last_use = None
        self.connection = http.client.HTTPSConnection(urllib.parse.urlsplit(origin).netloc, timeout=25)

    def open(self, request, timeout):
        if not request.full_url.startswith(self.origin + "/"):
            raise QueryError("ORIGIN")
        request.add_header("Accept-Encoding", "gzip")
        self.jar.add_cookie_header(request)
        # Drop an idle socket before sending anything. Never replay a request.
        if self.last_use is not None and time.monotonic() - self.last_use > 20:
            self.connection.close()
        self.last_use = time.monotonic()
        self.connection.request(request.method, request.selector, request.data, dict(request.header_items()))
        response = self.connection.getresponse()
        response.url = request.full_url  # HTTPConnection never follows a redirect.
        self.jar.extract_cookies(response, request)
        return response

    def close(self):
        self.connection.close()


def _read_body(response):
    body = response.read(MAX_BODY + 1)
    if len(body) > MAX_BODY:
        raise QueryError("RESPONSE_TOO_LARGE")
    if response.headers.get("Content-Encoding", "").lower() == "gzip":
        with gzip.GzipFile(fileobj=io.BytesIO(body)) as compressed:
            body = compressed.read(MAX_BODY + 1)
        if len(body) > MAX_BODY:
            raise QueryError("RESPONSE_TOO_LARGE")
    return body


class Session:
    GET = {"/account/signin", "/Home", "/Dashboard", "/Dashboard/Retail", "/Setting/Info"}
    POST = {"/account/SignIn", "/Product/FindProduct", "/Product/LoadProductSummary", "/Product/LoadProductsByPage"}

    def __init__(self, origin, expected_user_id, opener=None, *, keep_alive=False):
        parsed = urllib.parse.urlsplit(origin)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
            raise QueryError("ORIGIN")
        self.origin = "https://" + parsed.netloc
        self.user_id = exact_id(expected_user_id)
        if isinstance(opener, urllib.request.OpenerDirector) and not any(isinstance(handler, NoRedirect) for handler in opener.handlers):
            raise QueryError("REQUEST_CONTEXT_REQUIRED")
        self.jar = None if opener is not None else http.cookiejar.CookieJar()
        if opener is None:
            # Keep configured proxy handling and all non-query callers on urllib.
            if keep_alive and not {"https", "all"}.intersection(urllib.request.getproxies()):
                opener = _QueryConnection(self.origin, self.jar)
            else:
                opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPCookieProcessor(self.jar))
        self.opener = opener
        self._idle = []
        self._lock = threading.Lock()

    def close(self):
        for reader in self._idle:
            reader.close()
        self._idle.clear()
        if self.jar is not None:
            if isinstance(self.opener, _QueryConnection):
                self.opener.close()
            self.jar.clear()

    def _encode_body(self, relative, form, headers):
        pairs = form.items() if isinstance(form, dict) else form
        encoded = []
        for key, value in pairs:
            for item in value if isinstance(value, list) else [value]:
                if not isinstance(item, (str, int, float, bool)):
                    raise QueryError("FORM_VALUE")
                encoded.append((key, str(item).lower() if isinstance(item, bool) else item))
        data = urllib.parse.urlencode(encoded).encode()
        headers.update({"Origin": self.origin, "X-Requested-With": "XMLHttpRequest",
                        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
        return data

    def request(self, relative, form=None, landing_hops=0):
        url = urllib.parse.urljoin(self.origin, relative)
        parsed = urllib.parse.urlsplit(url)
        method = "POST" if form is not None else "GET"
        if ("https://" + parsed.netloc != self.origin or parsed.scheme != "https" or parsed.username
                or parsed.password or parsed.fragment or parsed.path not in (self.POST if form is not None else self.GET)):
            raise QueryError("READ_ONLY_ROUTE")
        headers = {"Accept": "application/json,text/html;q=0.9", "Referer": self.origin + "/Product/Manage"}
        data = None
        if form is not None:
            data = self._encode_body(relative, form, headers)
        try:
            try:
                response = self.opener.open(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=25)
            except urllib.error.HTTPError as error:
                response = error
            with response:
                if urllib.parse.urlsplit(response.geturl()).netloc != parsed.netloc or not response.geturl().startswith(self.origin + "/"):
                    raise QueryError("ORIGIN")
                status = response.status
                if status in (301, 302, 303, 307, 308) and method == "GET" and landing_hops:
                    location = response.headers.get("Location")
                    destination = urllib.parse.urljoin(url, location or "")
                    target = urllib.parse.urlsplit(destination)
                    if (not location or "https://" + target.netloc != self.origin or target.scheme != "https"
                            or target.username or target.password or target.fragment
                            or target.path not in ("/Home", "/Dashboard", "/Dashboard/Retail")):
                        raise QueryError("LOGIN_DESTINATION")
                    if isinstance(self.opener, _QueryConnection):
                        _read_body(response)  # Drain before reusing the connection.
                    return self.request(destination, landing_hops=landing_hops - 1)
                if status in (401, 403) or 300 <= status < 400:
                    raise QueryError("ACCESS_OR_SESSION")
                if not 200 <= status < 300:
                    raise QueryError("HTTP_OUTCOME")
                text = _read_body(response).decode("utf-8-sig").strip()
        except QueryError:
            raise
        except Exception:
            raise QueryError("TRANSPORT_OR_RESPONSE") from None
        if text.startswith("<"):
            return text
        try:
            value = json.loads(text)
        except (ValueError, TypeError):
            raise QueryError("RESPONSE_CONTRACT") from None
        if not isinstance(value, (dict, list)):
            raise QueryError("RESPONSE_CONTRACT")
        if isinstance(value, dict) and (value.get("successed") is False or value.get("success") is False):
            raise QueryError("BUSINESS_REJECTED")
        return value

    def _login_destination(self, credentials):
        if credentials.get("mode") != "owner":
            raise QueryError("EMPLOYEE_REQUIRES_EXISTING_WEB_SESSION")
        self.request("/account/signin")
        answer = self.request("/account/SignIn?noLog=", {"userName": credentials["account"],
            "password": credentials["password"], "returnUrl": "", "screenSize": "1920*1080"})
        if (not isinstance(answer, dict) or answer.get("successed") is not True
                or answer.get("showVerification") or not isinstance(answer.get("msg"), str)):
            raise QueryError("LOGIN_NOT_COMPLETED")
        next_url = urllib.parse.urlsplit(urllib.parse.urljoin(self.origin, answer["msg"]))
        if (next_url.scheme != "https" or "https://" + next_url.netloc != self.origin or next_url.username
                or next_url.password or next_url.fragment or "/signin" in next_url.path.lower()):
            raise QueryError("LOGIN_DESTINATION")
        return urllib.parse.urlunsplit(next_url)

    def login(self, credentials):
        self.request(self._login_destination(credentials), landing_hops=3)

    def confirm_store(self):
        html = self.request("/Setting/Info")
        if isinstance(html, dict):
            parts = [html[key] for key in ("contentView", "view", "mainTableView", "historySummaryView", "summaryView") if isinstance(html.get(key), str)]
            html = parts[0] if len(parts) == 1 else ""
        matches = re.findall(r'''\bvar\s+userId\s*=\s*['"]([0-9]+)['"]''', html if isinstance(html, str) else "")
        if matches != [self.user_id]:
            raise QueryError("STORE_MISMATCH")

    def read_product(self, product_id):
        self.confirm_store()
        return self._read_product(product_id)

    def _read_product(self, product_id):
        result = self.request("/Product/FindProduct", {"productId": product_id})
        product = result.get("product") if isinstance(result, dict) and result.get("successed") is True else None
        if not isinstance(product, dict):
            raise QueryError("PRODUCT_CONTRACT")
        if exact_id(product.get("userId")) != self.user_id:
            raise QueryError("PRODUCT_STORE_MISMATCH")
        if exact_id(product.get("id")) != product_id:
            raise QueryError("PRODUCT_ID_MISMATCH")
        return product

    def search(self, keyword, enable, page_size, max_pages):
        self.confirm_store()
        form = {"userId": self.user_id, "groupBySpu": False, "categorysJson": "[]", "enable": enable,
                "supplierUid": "", "productTagUidsJson": "[]", "keyword": keyword.strip()}

        def summary():
            result = self.request("/Product/LoadProductSummary", form)
            count = result.get("totalRecord") if isinstance(result, dict) else None
            if not isinstance(result, dict) or result.get("successed") is not True or type(count) is not int or not 0 <= count <= 9007199254740991:
                raise QueryError("PRODUCT_SUMMARY_CONTRACT")
            return count

        total = summary()
        pages = min(max_pages, (total + page_size - 1) // page_size)
        records, seen = [], set()
        for page in range(1, pages + 1):
            result = self.request("/Product/LoadProductsByPage", {**form, "pageIndex": page, "pageSize": page_size, "orderColumn": "", "asc": False})
            if not isinstance(result, dict) or result.get("successed") is not True or not isinstance(result.get("contentView"), str):
                raise QueryError("PRODUCT_PAGE_CONTRACT")
            rows = []
            for tag in re.findall(r'''<tr\b(?:[^"'<>]|"[^"]*"|'[^']*')*>''', result["contentView"], re.I):
                product_id = re.search(r'''\sdata\s*=\s*["']([0-9]+)["']''', tag, re.I)
                if not product_id:
                    continue
                uid = re.search(r'''\sdata-uid\s*=\s*["']([0-9]+)["']''', tag, re.I)
                if not uid or product_id[1] in seen:
                    raise QueryError("PRODUCT_SEARCH_CHANGED")
                seen.add(product_id[1])
                rows.append({"id": product_id[1], "uid": uid[1]})
            if len(rows) != min(page_size, total - (page - 1) * page_size):
                raise QueryError("PRODUCT_PAGE_COUNT")
            records.extend(rows)
        self.confirm_store()
        if total and summary() != total:
            raise QueryError("PRODUCT_SEARCH_CHANGED")
        return {"records": records, "totalRecord": total, "pages": pages, "complete": len(records) == total}


class _OwnerQuerySession(Session):
    """Private product reads only. A verified branch can skip the dashboard and settings HTML."""

    POST = Session.POST | {"/Account/LoadSubStoresWithGradeDDLJson"}

    def login(self, credentials):
        self._landing = self._login_destination(credentials)
        if urllib.parse.urlsplit(self._landing).path not in ("/Home", "/Dashboard", "/Dashboard/Retail"):
            raise QueryError("LOGIN_DESTINATION")
        self._account = credentials["account"]

    def _selector(self):
        reply = self.request("/Account/LoadSubStoresWithGradeDDLJson", {"withParent": True})
        rows = reply.get("stores") if isinstance(reply, dict) and reply.get("successed") is True else None
        if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
            raise QueryError("STORE_SELECTOR_CONTRACT")
        return rows

    def parent_scope(self, targets):
        """Bind the signed-in parent and return only requested, visible store IDs."""
        rows = self._selector()
        by_id = {exact_id(row.get("id")): row for row in rows}
        parents = [uid for uid, row in by_id.items() if row.get("isParent") == 1]
        accounts = [uid for uid, row in by_id.items() if row.get("account") == self._account]
        if (len(by_id) != len(rows) or parents != [self.user_id] or accounts != [self.user_id]
                or any(type(row.get("isParent")) is not int or row["isParent"] not in (0, 1) for row in rows)):
            raise QueryError("STORE_MISMATCH")
        return frozenset(targets.values()).intersection(by_id)

    def confirm_store(self):
        if self._account is None:
            return super().confirm_store()
        rows = self._selector()
        matches = [row for row in rows if exact_id(row.get("id")) == self.user_id]
        if len(matches) != 1 or matches[0].get("account") not in (None, "", self._account):
            raise QueryError("STORE_MISMATCH")
        row = matches[0]
        if (len(rows) == 1 and row.get("account") == self._account
                and type(row.get("isParent")) is int and row["isParent"] == 0):
            self._landing = None
            return
        if self._landing is None:
            raise QueryError("STORE_MISMATCH")  # The scope changed after the first check.
        # A parent or multi-store list only establishes visibility. Use the original
        # identity check in the same session, without submitting credentials again.
        self._account = None
        self.request(self._landing, landing_hops=3)
        super().confirm_store()


class _ChainTarget(Session):
    """One scoped reader. The parent session checks the live selector around the whole batch."""

    GET = set()
    POST = {"/Product/LoadProductSummary", "/Product/LoadProductsByPage", "/Product/FindProduct"}

    def __init__(self, parent, target_id, visible):
        if target_id not in visible:
            raise QueryError("STORE_NOT_VISIBLE")
        super().__init__(parent.origin, target_id, keep_alive=True)
        self._visible = visible
        # Separate connections and cookie jars let stores run concurrently without
        # switching the parent account, reauthenticating or sharing a mutable socket.
        for cookie in parent.jar:
            self.jar.set_cookie(copy(cookie))

    def confirm_store(self):
        if self.user_id not in self._visible:
            raise QueryError("STORE_NOT_VISIBLE")


@contextmanager
def borrow_reader(parent, kind, store, visible):
    """Lease one private socket for one identity, route allowlist and store. Cache no responses."""
    if store not in visible:
        raise QueryError("STORE_NOT_VISIBLE")
    with parent._lock:
        reader = next((r for r in reversed(parent._idle) if type(r) is kind and r.user_id == store), None)
        if reader is not None:
            parent._idle.remove(reader)
    if reader is None:
        reader = kind(parent, store, visible)
    else:
        reader._visible = visible
        for cookie in parent.jar:
            reader.jar.set_cookie(copy(cookie))
    try:
        yield reader
    except BaseException:
        reader.close()
        raise
    else:
        reader.jar.clear()
        with parent._lock:
            if len(parent._idle) >= 12:
                parent._idle.pop(0).close()
            parent._idle.append(reader)


class _DiscountReader(_ChainTarget):
    def __init__(self, parent, target_id, visible):
        import product_discounts
        super().__init__(parent, target_id, visible)
        self.GET, self.POST = product_discounts.GET, product_discounts.POST


def _query_ids(product_ids, keyword, barcode, enable, page_size, max_pages):
    if (not isinstance(product_ids, (list, tuple)) or sum((bool(product_ids), keyword is not None, barcode is not None)) != 1
            or any(value is not None and (not isinstance(value, str) or not value.strip()) for value in (keyword, barcode))):
        raise QueryError("PRODUCT_INPUT")
    ids = list(dict.fromkeys(exact_id(value) for value in product_ids))
    if enable not in ("0", "1") or type(page_size) is not int or page_size not in (10, 20, 50, 100) or type(max_pages) is not int or not 1 <= max_pages <= 100:
        raise QueryError("PRODUCT_SEARCH_INPUT")
    return ids


def _promotion_data(session, stores):
    """Only the four pricing routes are allowed in these read-only workers."""
    import product_discounts as discounts
    denied = threading.Event()

    def read(path, form=None):
        if denied.is_set():
            raise QueryError("ACCESS_OR_SESSION")
        try:
            if session.jar is None:
                reader = Session(session.origin, session.user_id, session.opener)
                reader.GET, reader.POST = discounts.GET, discounts.POST
                return reader.request(path, form)
            with borrow_reader(session, _DiscountReader, session.user_id, {session.user_id}) as reader:
                return reader.request(path, form)
        except QueryError as exc:
            if exc.code == "ACCESS_OR_SESSION":
                denied.set()
            raise

    return discounts.load(read, stores, workers=6 if session.jar is not None else 1)


def _apply_discounts(result, products, catalog):
    import product_discounts as discounts
    instant = datetime.now(discounts.LONDON)
    result["discountsCheckedAt"] = instant.isoformat(timespec="seconds")
    for row, source in zip(result["products"], products, strict=True):
        terms = discounts.evaluate(source, catalog, instant)
        row["discounts"] = terms
        if terms["coverage"] != "complete":
            result["complete"] = False


def query_products(origin, expected_user_id, product_ids=(), keyword=None, barcode=None, enable="1", page_size=50,
                   max_pages=20, credentials=None, opener=None, *, discounts=False):
    ids = _query_ids(product_ids, keyword, barcode, enable, page_size, max_pages)
    if credentials is None and opener is None:
        raise QueryError("QUERY_SETUP_REQUIRED")
    session = (_OwnerQuerySession(origin, expected_user_id, keep_alive=True) if opener is None
               else Session(origin, expected_user_id, opener))
    return _query_session(session, credentials, ids, keyword, barcode, enable, page_size, max_pages,
                          check_discounts=discounts)


def _query_session(session, credentials, ids, keyword, barcode, enable, page_size, max_pages,
                   *, check_discounts=False, discount_inputs=None, close=True):
    try:
        if credentials is not None:
            session.login(credentials)
        if ids:
            session.confirm_store()
            search = {"records": [{"id": value} for value in ids], "complete": True}
        else:
            # search() checks the target before and after paging.
            search = session.search(keyword if keyword is not None else barcode, enable, page_size, max_pages)
        products = []
        if check_discounts:
            discount_inputs = []
        for record in search["records"]:
            # Each detail independently binds userId, record ID and the listed UID.
            product = session._read_product(record["id"])
            if record.get("uid") and exact_id(product.get("uid")) != record["uid"]:
                raise QueryError("PRODUCT_UID_MISMATCH")
            aliases = product.get("productExtBarcodes")
            if aliases is not None and (not isinstance(aliases, list) or any(not isinstance(item, dict) or not isinstance(item.get("extBarcode"), str) for item in aliases)):
                raise QueryError("PRODUCT_BARCODE_CONTRACT")
            if barcode is not None:
                if product.get("barcode") != barcode.strip() and not any(item.get("extBarcode") == barcode.strip() for item in (aliases or [])):
                    continue
            row = {key: product.get(key) for key in (
                "id", "uid", "userId", "name", "barcode", "sellPrice", "enable",
                "stock", "baseUnitName", "noStock", "ignoreStock", "isEnableVirtualStock")}
            for key in ("id", "uid", "userId"):
                if row[key] is not None:
                    row[key] = exact_id(row[key])
            row["productExtBarcodes"] = [{"extBarcode": item.get("extBarcode")} for item in aliases] if isinstance(aliases, list) else None
            products.append(row)
            if discount_inputs is not None:
                # Keep only the matching fields in memory. No raw DTOs in output.
                discount_inputs.append({k: product[k] for k in (
                    "uid", "userId", "enable", "sellPrice", "categoryUid", "category", "productTags",
                    "productCommonAttribute", "customerPrices", "customerPrice", "isCustomerDiscount"
                ) if k in product})
        result = {"verified": True, "complete": search["complete"],
                  "queriedAt": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"), "products": products}
        if not ids:
            result["search"] = {"keyword": keyword if keyword is not None else barcode, "enable": enable,
                                "totalRecord": search["totalRecord"], "pages": search["pages"]}
        if check_discounts and products:
            _apply_discounts(result, discount_inputs, _promotion_data(session, [session.user_id]))
            session.confirm_store()
        return result
    finally:
        if close:
            session.close()


def _store_results(targets, lookup, workers):
    if len(targets) == 1:
        return lookup(next(iter(targets)))

    def independent_lookup(block):
        try:
            return lookup(block)
        except QueryError as error:
            return {"verified": False, "complete": False, "error": error.code}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        stores = dict(zip(targets, pool.map(independent_lookup, targets)))
    return {"verified": all(r["verified"] for r in stores.values()),
            "complete": all(r["complete"] for r in stores.values()), "stores": stores}


def _chain_inputs(targets, product_ids, keyword, barcode, enable, page_size, max_pages):
    codes = barcode if isinstance(barcode, (list, tuple)) else [barcode]
    if not 1 <= len(codes) <= 50 or (isinstance(barcode, (list, tuple)) and
                                   any(not isinstance(v, str) or not v.strip() for v in codes)):
        raise QueryError("PRODUCT_INPUT")
    ids = _query_ids(product_ids, keyword, codes[0], enable, page_size, max_pages)
    targets = {label: exact_id(uid) for label, uid in targets.items()}
    if not targets or (ids and len(targets) > 1) or len(set(targets.values())) != len(targets):
        raise QueryError("STORE_MAP")
    return targets, ids, list(dict.fromkeys(v.strip() if v else v for v in codes))


def query_chain(origin, parent_id, credentials, targets, product_ids=(), keyword=None, barcode=None,
                enable="1", page_size=50, max_pages=20, *, discounts=False):
    """One configured parent login for a read-only batch, even for a single branch."""
    args = _chain_inputs(targets, product_ids, keyword, barcode, enable, page_size, max_pages)
    parent = _OwnerQuerySession(origin, parent_id, keep_alive=True)
    try:
        parent.login(credentials)
        return _lookup_chain(parent, *args, keyword, enable, page_size, max_pages, discounts)
    finally:
        parent.close()


def query_scoped(parent, targets, product_ids=(), keyword=None, barcode=None,
                 enable="1", page_size=50, max_pages=20, *, discounts=True):
    """Use a live London session. Recheck scope and reload products and promotions on every call."""
    args = _chain_inputs(targets, product_ids, keyword, barcode, enable, page_size, max_pages)
    return _lookup_chain(parent, *args, keyword, enable, page_size, max_pages, discounts)


def _lookup_chain(parent, targets, ids, codes, keyword, enable, page_size, max_pages, discounts):
    visible = parent.parent_scope(targets)
    inputs = {label: [] for label in targets} if discounts else {}

    def lookup(label):
        def search(code):
            sources = [] if discounts else None
            with borrow_reader(parent, _ChainTarget, targets[label], visible) as reader:
                part = _query_session(reader, None, ids, keyword, code, enable, page_size, max_pages,
                                      discount_inputs=sources, close=False)
            return part, sources

        if len(codes) == 1:
            part, sources = search(codes[0])
            if discounts:
                inputs[label] = sources
            return part

        # Bound the total number of catalog connections even for a three-store lookup.
        with ThreadPoolExecutor(max_workers=min(len(codes), max(1, 4 // len(targets)))) as pool:
            pairs = list(pool.map(search, codes))
        seen, searches = {}, []
        for part, sources in pairs:
            rows = part["products"]
            searches.append(dict(part["search"], matches=len(rows), productIds=[row["id"] for row in rows]))
            for i, row in enumerate(rows):
                # Multiple barcodes of one SKU must never multiply its stock.
                value = (row, sources[i] if discounts else None)
                if seen.setdefault(row["id"], value) != value:
                    raise QueryError("PRODUCT_SEARCH_CHANGED")
        if discounts:
            inputs[label] = [source for row, source in seen.values()]
        return dict(verified=True, complete=all(p["complete"] for p, _ in pairs),
                    queriedAt=max(p["queriedAt"] for p, _ in pairs), searches=searches,
                    products=[row for row, source in seen.values()])

    if discounts and visible:
        # Product paging and promotion lists start together after one verified login.
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(_promotion_data, parent, visible)
            result = _store_results(targets, lookup, workers=3)
            catalog = pending.result()
        for label in targets:
            scoped = result if len(targets) == 1 else result["stores"][label]
            if scoped["verified"] and scoped["products"]:
                _apply_discounts(scoped, inputs[label], catalog)
                result["complete"] = result["complete"] and scoped["complete"]
    else:
        result = _store_results(targets, lookup, workers=3)
    if parent.parent_scope(targets) != visible:
        raise QueryError("STORE_MISMATCH")
    return result


class PrivateArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise QueryError("ARGUMENTS")


def _unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise QueryError("STORE_MAP")
    return obj


def _store_config(path, blocks, origin=None):
    """Keep the login identity separate from the explicitly requested stores."""
    try:
        config = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
    except (OSError, ValueError):
        raise QueryError("STORE_MAP") from None
    if not isinstance(config, dict) or set(config) - {"sharedLogin"} != {"origin", "stores"}:
        raise QueryError("STORE_MAP")
    tenant, stores = config["origin"], config["stores"]
    if (not isinstance(tenant, str) or not re.fullmatch(r"https://[a-z0-9-]+\.pospal\.cn", tenant)
            or (origin and origin.rstrip("/") != tenant)):
        raise QueryError("ORIGIN")
    if (not isinstance(stores, dict) or not blocks or len(blocks) != len(set(blocks))
            or any(not block or block not in stores for block in blocks)
            or any(not isinstance(v, str) or not re.fullmatch(r"[1-9][0-9]*", v) for v in stores.values())
            or len(set(stores.values())) != len(stores)):
        raise QueryError("STORE_MAP")
    login = None
    if "sharedLogin" in config:
        owner = config["sharedLogin"]
        if (not isinstance(owner, dict) or set(owner) != {"block", "store"}
                or not isinstance(owner["block"], str) or not owner["block"].strip()
                or not isinstance(owner["store"], str) or owner["store"] not in stores):
            raise QueryError("STORE_MAP")
        login = (owner["block"], stores[owner["store"]])
    return tenant, {block: stores[block] for block in blocks}, login


def mapped_targets(path, blocks, origin=None):
    return _store_config(path, blocks, origin)[:2]


def main(argv=None):
    parser = PrivateArgumentParser(description=__doc__)
    for name in ("origin", "expected-user-id", "project-dir", "credential-file", "keyword"):
        parser.add_argument("--" + name)
    parser.add_argument("--barcode", action="append", help="Exact barcode. Repeat with a shared London login.")
    parser.add_argument("--store", action="append", help="Target store. Repeat with --store-map to compare stores.")
    parser.add_argument("--store-map", help="Trusted project JSON with origin, store IDs and optional sharedLogin.")
    parser.add_argument("--product-id", action="append", default=[])
    parser.add_argument("--enable", default="1")
    parser.add_argument("--page-size", type=int, default=50)
    parser.add_argument("--max-pages", type=int, default=20)
    parser.add_argument("--discounts", action=argparse.BooleanOptionalAction, default=True,
                        help="Check discounts with prices (default). Use --no-discounts only for non-price lookups.")
    args = parser.parse_args(argv)
    origin = args.origin or os.environ.get("POSPAL_URL")
    blocks = args.store or [os.environ.get("POSPAL_STORE")]
    project = Path(args.project_dir or os.getcwd())
    login = None
    if args.store_map:
        if args.expected_user_id is not None or (len(blocks) > 1 and args.product_id):
            raise QueryError("ARGUMENTS")
        origin, targets, login = _store_config(project / args.store_map, blocks, origin)
    else:
        if not origin or len(blocks) != 1 or not blocks[0] or not args.expected_user_id:
            raise QueryError("QUERY_SETUP_REQUIRED")
        targets = {blocks[0]: args.expected_user_id}

    if args.barcode:
        if len(args.barcode) == 1:
            args.barcode = args.barcode[0]
        elif login is None:
            raise QueryError("SHARED_LOGIN_REQUIRED")

    def lookup(block):
        credentials = resolve_credentials(block, project, args.credential_file)
        return query_products(origin, targets[block], args.product_id, args.keyword, args.barcode,
                              args.enable, args.page_size, args.max_pages, credentials=credentials, discounts=args.discounts)

    if login is not None:
        block, parent_id = login
        credentials = resolve_credentials(block, project, args.credential_file)
        result = query_chain(origin, parent_id, credentials, targets, args.product_id,
                             args.keyword, args.barcode, args.enable, args.page_size, args.max_pages,
                             discounts=args.discounts)
    else:
        result = _store_results(targets, lookup, workers=2)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["verified"]:
        return 1
    return 0 if result["complete"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(json.dumps({"error": error.code if isinstance(error, QueryError) else "QUERY_FAILED",
                          "hint": "Check the skill setup and query reference; do not retry rejected credentials."}), file=sys.stderr)
        sys.exit(1)
