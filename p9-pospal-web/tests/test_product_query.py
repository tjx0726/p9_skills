import contextlib
import email.message
import gzip
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("product_query", ROOT / "scripts/query_products.py")
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)
FIXTURES = json.loads((ROOT / "tests/product-query-fixtures.json").read_text())
ORIGIN = "https://pospal.example.test"
FAKE_ACCESS = {"mode": "owner", "account": "FAKE-OWNER", "password": "FAKE-PASSWORD"}


class Response:
    def __init__(self, url, value, status=200, headers=None):
        self.url, self.status, self.headers = url, status, headers or {}
        self.body = value.encode() if isinstance(value, str) else json.dumps(value).encode()

    def geturl(self):
        return self.url

    def info(self):
        return self.headers

    def read(self, size):
        return self.body[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class Service:
    """No sockets, files or business writes; all routes/data are synthetic."""
    def __init__(self, options=None):
        self.options = options or {}
        self.products = self.options.get("products", FIXTURES["products"])
        self.calls, self.summary_reads = [], 0
        self.signed_in = False

    def open(self, request, timeout):
        parsed = urllib.parse.urlsplit(request.full_url)
        if "https://" + parsed.netloc != ORIGIN:
            raise AssertionError("foreign synthetic request")
        path = parsed.path
        form = {key: values[-1] for key, values in urllib.parse.parse_qs((request.data or b"").decode(), keep_blank_values=True).items()}
        self.calls.append((path, request.method, form))
        answer = lambda value, status=200, headers=None: Response(request.full_url, value, status, headers)
        if path == "/account/signin":
            return answer("<html>Login</html>")
        if path == "/account/SignIn":
            if form.get("userName") != "FAKE-OWNER" or form.get("password") != "FAKE-PASSWORD":
                raise AssertionError("synthetic owner mismatch")
            if self.options.get("loginRejected"):
                return answer({"successed": False})
            self.signed_in = True
            return answer({"successed": True, "showVerification": self.options.get("showVerification", False),
                           "msg": "https://wrong.example.test/Home" if self.options.get("foreignRoute") else "/Home"})
        if not self.signed_in:
            return answer("", 302, {"Location": "/account/signin"})
        if path == "/Home":
            return answer("", 302, {"Location": self.options.get("landingRedirect", "/Dashboard")})
        if path == "/Dashboard":
            return answer("", 302, {"Location": "/Dashboard/Retail"})
        if path == "/Dashboard/Retail":
            return answer("<html>Dashboard</html>")
        if path == "/Account/LoadSubStoresWithGradeDDLJson":
            if request.method != "POST" or form != {"withParent": "true"}:
                raise AssertionError("wrong selector scope")
            if self.options.get("denied"):
                return answer("", 403)
            rows = self.options.get("selector", [{"id": 100, "account": "FAKE-OWNER", "isParent": 1}])
            if self.options.get("switchAfterPage") and self.summary_reads:
                rows = [{"id": 200, "account": "FAKE-OWNER", "isParent": 0}]
            return answer({"successed": True, "stores": rows})
        if path == "/Setting/Info":
            switched = self.options.get("switchAfterPage") and any(p == "/Product/LoadProductsByPage" for p, _, _ in self.calls)
            return answer("<script>var userId = '%s';</script>" % ("200" if self.options.get("wrongStore") or switched else "100"))
        if path == "/Product/LoadProductSummary":
            if (form.get("userId"), form.get("groupBySpu"), form.get("categorysJson"), form.get("productTagUidsJson")) != ("100", "false", "[]", "[]"):
                raise AssertionError("synthetic scope mismatch")
            self.summary_reads += 1
            count = len(self.products) + (1 if self.options.get("summaryChange") and self.summary_reads > 1 else 0)
            return answer({"successed": True, "totalRecord": count})
        if path == "/Product/LoadProductsByPage":
            size = int(form["pageSize"])
            page = 1 if self.options.get("repeatPage") else int(form["pageIndex"])
            rows = []
            for product in self.products[(page - 1) * size:page * size]:
                uid = "" if self.options.get("missingRowUid") else 'data-uid="%s"' % product["uid"]
                rows.append('<tr data="%s" %s><td>synthetic</td></tr>' % (product["id"], uid))
            return answer({"successed": True, "contentView": "<tr><th>Header</th></tr>" + "".join(rows)})
        if path == "/Product/FindProduct":
            product = next(product for product in self.products if product["id"] == form["productId"])
            fields = {"userId": 200} if form["productId"] == self.options.get("wrongDetailStoreAt") else self.options.get("productFields", {})
            return answer({"successed": True, "product": {**product, **fields}})
        raise AssertionError("unexpected synthetic route")


def run_case(case):
    service = Service(case.get("options"))
    inputs = {"product_ids" if key == "productIds" else "page_size" if key == "pageSize" else "max_pages" if key == "maxPages" else key: value for key, value in case["input"].items()}
    try:
        if "selector" in service.options:
            class TestConnection:
                def __init__(self, origin, jar):
                    self.open = service.open

                def close(self):
                    pass
            with patch.object(q.urllib.request, "getproxies", return_value={}), patch.object(q, "_QueryConnection", TestConnection):
                result = q.query_products(ORIGIN, "100", credentials=FAKE_ACCESS, **inputs)
        else:
            result = q.query_products(ORIGIN, "100", credentials=FAKE_ACCESS, opener=service, **inputs)
        result.pop("queriedAt")
        return result, service
    except q.QueryError as error:
        return {"error": error.code}, service


class SharedLoginTests(unittest.TestCase):
    """Every reader must present the same synthetic login issued to the parent."""
    def setUp(self):
        self.calls, self.jars = [], []
        self.rows = [{"id": 100, "isParent": 1, "account": "FAKE-OWNER"},
                     {"id": 101, "isParent": 0}, {"id": 102, "isParent": 0}]
        self.after, self.wrong_detail, self.denied = None, False, False
        self.broken_discounts = False
        self.enabled = 1
        test = self

        class ChainConnection:
            def __init__(self, origin, jar):
                self.jar = jar
                test.jars.append(jar)

            def close(self):
                pass

            def open(self, request, timeout):
                url = request.full_url
                path = urllib.parse.urlsplit(url).path
                form = dict(urllib.parse.parse_qsl((request.data or b"").decode()))
                store = form.get("userId")
                test.calls.append((path, store))
                if path == "/account/signin":
                    return Response(url, "<html>Login</html>")
                if path == "/account/SignIn":
                    test.assertEqual(form["userName"], "FAKE-OWNER")
                    if test.denied:
                        return Response(url, {"successed": False})
                    fields = email.message.Message()
                    fields["Set-Cookie"] = "auth=synthetic; Secure; Path=/"
                    reply = Response(url, {"successed": True, "msg": "/Home"}, headers=fields)
                    self.jar.extract_cookies(reply, request)
                    return reply
                self.jar.add_cookie_header(request)
                test.assertEqual(request.get_header("Cookie"), "auth=synthetic")
                if path == "/Account/LoadSubStoresWithGradeDDLJson":
                    test.assertEqual(form, {"withParent": "true"})
                    rows = test.after if test.after is not None and any(s for _, s in test.calls) else test.rows
                    return Response(url, {"successed": True, "stores": rows})
                if path == "/Product/LoadProductSummary":
                    return Response(url, {"successed": True, "totalRecord": 1})
                if path == "/Customer/Manage":
                    return Response(url, '<script>var categorys = [{"userId":"100","uid":"201","txtUid":"201",'
                                    '"enable":1,"name":"Example","discount":100,"discountType":0,'
                                    '"IsExistCustomerCategoryDiscount":false}];</script>')
                if path == "/Promotion/Manage":
                    return Response(url, '<script>var limitPaymentMethodOptions = [];</script>')
                if path == "/Promotion/LoadPromotionsByPage":
                    test.assertEqual(form['status'], '1')
                    content = '<tr data="601" data-ruleuserid="100"></tr>'
                    return Response(url, dict(successed=True, totalRecord=1, contentView=content))
                if path == "/Promotion/FindPromotion":
                    test.assertEqual(form, {"ruleId": "601"})
                    rule = dict(uid="602", txtUid="602", id="601", name="Example", type="PromotionProductDiscount",
                                userId="100", enable=1, assignUserIds=["101","102"], forRShop=True, forEShop=False,
                                forCustomer=False, customercategorys=[], enjoyCustomerDiscount=False,
                                startDatetime="2000-01-01 00:00:00", endDatetime="2100-01-01 00:00:00")
                    return Response(url, dict(successed=not test.broken_discounts, promotionRule=rule,
                        productRules=[dict(promotionRuleUid="602", userId="100", productUid="9007199254740999",
                                           discountType=1,discount=90)]))
                if path == "/Product/LoadProductsByPage":
                    return Response(url, {"successed": True, "contentView": f'<tr data="{store}0" data-uid="9007199254740999"></tr>'})
                if path == "/Product/FindProduct":
                    target = form["productId"][:-1]
                    return Response(url, {"successed": True, "product": {
                        "id": form["productId"], "uid": "9007199254740999", "barcode": "001",
                        "customerPrices": [], "isCustomerDiscount": 1, "enable": test.enabled,
                        "productExtBarcodes": [{"extBarcode": "ALT"}],
                        "userId": "100" if test.wrong_detail else target, "stock": int(target) - 100,
                        "sellPrice": int(target) - 90, "name": "Test"}})
                raise AssertionError("unexpected route")

        for replacement in (patch.object(q, "_QueryConnection", ChainConnection),
                            patch.object(q.urllib.request, "getproxies", return_value={})):
            replacement.start()
            self.addCleanup(replacement.stop)

    def tearDown(self):
        self.assertTrue(all(len(jar) == 0 for jar in self.jars))
        self.assertLessEqual(self.calls.count(("/account/SignIn", None)), 1)
        self.assertFalse(any(p in ("/Home", "/Setting/Info") for p, _ in self.calls))

    def test_cli_reuses_one_parent_login_for_three_separately_bound_targets(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(q.os.environ, {}, clear=True):
            config = {"origin": "https://example.pospal.cn", "stores": {"london": "100", "cw": "101", "bow": "102"},
                      "sharedLogin": {"store": "london", "block": "master"}}
            (Path(temp) / "stores.json").write_text(json.dumps(config))
            (Path(temp) / ".env").write_text("pospal_master_username=FAKE-OWNER\npospal_master_password=FAKE-PASSWORD")
            args = ["--project-dir", temp, "--store-map", "stores.json", "--store", "london",
                    "--store", "cw", "--store", "bow", "--keyword", "Test"]
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(q.main(args), 0)
            self.assertNotIn("FAKE-", out.getvalue())
            stores = json.loads(out.getvalue())["stores"]
            self.assertEqual(list(stores), ["london", "cw", "bow"])
            for i, row in enumerate(stores.values()):
                product = row["products"][0]
                self.assertEqual((product["userId"], product["stock"], product["sellPrice"]), (str(100 + i), i, 10 + i))
            self.assertEqual(self.calls.count(("/account/SignIn", None)), 1)
            self.assertEqual(self.calls.count(("/Account/LoadSubStoresWithGradeDDLJson", None)), 2)
            self.assertEqual(sum(p == "/Product/FindProduct" for p, _ in self.calls), 3)
            self.assertEqual(sum(p == "/Promotion/FindPromotion" for p, _ in self.calls), 1)
            self.assertEqual(sum(p == "/Customer/Manage" for p, _ in self.calls), 1)
            self.assertEqual(stores["london"]["products"][0]["discounts"]["promotions"], [])
            for store in ("cw", "bow"):
                terms = stores[store]["products"][0]["discounts"]
                self.assertEqual(terms["promotions"][0]["percentOff"], 10)

    def test_batch_shares_promotions_deduplicates_aliases_and_keeps_disabled(self):
        self.enabled = 0
        result = q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101"}, barcode=["001", "ALT", "001", "002"],
                               discounts=True)
        self.assertTrue(result["complete"])
        self.assertEqual([p["enable"] for p in result["products"]], [0])
        self.assertEqual([s["productIds"] for s in result["searches"]], [["1010"], ["1010"], []])
        self.assertEqual(sum(p == "/Promotion/FindPromotion" for p, _ in self.calls), 1)
        self.assertEqual(result["products"][0]["discounts"]["promotions"], [])

    def test_warm_query_rechecks_scope_stock_and_discounts(self):
        parent = q._OwnerQuerySession(ORIGIN, "100", keep_alive=True)
        try:
            parent.login(FAKE_ACCESS)
            stores = {"cw": "101"}
            first = q.query_scoped(parent, stores, barcode="001")
            self.assertTrue(first["complete"])
            self.broken_discounts = True
            second = q.query_scoped(parent, stores, barcode="001")
            self.assertFalse(second["complete"])
            self.assertEqual(self.calls.count(("/account/SignIn", None)), 1)
            self.assertEqual(self.calls.count(("/Account/LoadSubStoresWithGradeDDLJson", None)), 4)
            self.assertEqual(self.calls.count(("/Product/FindProduct", None)), 2)
            self.assertEqual(self.calls.count(("/Promotion/FindPromotion", None)), 2)
            self.assertEqual(sum(type(r) is q._ChainTarget for r in parent._idle), 1)
            self.assertTrue(all(len(r.jar) == 0 for r in parent._idle))
        finally:
            parent.close()

    def test_reject_bad_batch_before_login(self):
        for codes in ([], ["001", " "], ["001"] * 51):
            with self.assertRaisesRegex(q.QueryError, "PRODUCT_INPUT"):
                q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101"}, barcode=codes)
        self.assertFalse(self.calls)

    def test_failed_promotion_detail_keeps_retail_and_flags_incomplete(self):
        self.broken_discounts = True
        result = q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101"}, barcode="001", discounts=True)
        self.assertTrue(result["verified"])
        self.assertFalse(result["complete"])
        self.assertEqual(result["products"][0]["sellPrice"], 11)
        self.assertEqual(result["products"][0]["discounts"]["issues"], ["PROMOTION_DETAIL_UNVERIFIED"])

    def test_stock_only_skips_promotion_and_membership_requests(self):
        result = q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101", "bow": "102"},
                               keyword="Test", discounts=False)
        self.assertTrue(result["complete"])
        self.assertNotIn("discounts", result["stores"]["cw"]["products"][0])
        self.assertFalse(any(p.startswith(("/Promotion/", "/Customer/")) for p,_ in self.calls))

    def test_single_branch_omits_parent_and_other_branch(self):
        result = q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101"}, barcode="001")
        self.assertEqual(result["products"][0]["userId"], "101")
        self.assertEqual({s for _, s in self.calls if s}, {"101"})
        self.assertNotIn("stores", result)

    def test_invisible_store_never_queried_or_retried(self):
        result = q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101", "other": "103"}, keyword="Test")
        self.assertTrue(result["stores"]["cw"]["verified"])
        self.assertEqual(result["stores"]["other"]["error"], "STORE_NOT_VISIBLE")
        self.assertFalse(result["complete"])
        self.assertNotIn("103", [s for _, s in self.calls])

    def test_same_uid_wrong_store_is_rejected_even_for_known_id(self):
        self.wrong_detail = True
        with self.assertRaisesRegex(q.QueryError, "PRODUCT_STORE_MISMATCH"):
            q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101"}, product_ids=["1010"])

    def test_denied_parent_never_falls_back_to_branch_login(self):
        self.denied = True
        with self.assertRaisesRegex(q.QueryError, "BUSINESS_REJECTED"):
            q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101", "bow": "102"}, keyword="Test")
        self.assertEqual(len(self.calls), 2)

    def test_parent_identity_conflict_blocks_every_store(self):
        self.rows[0]["account"] = "FAKE-OTHER"
        with self.assertRaisesRegex(q.QueryError, "STORE_MISMATCH"):
            q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101"}, keyword="Test")
        self.assertFalse(any(p.startswith("/Product/") for p, _ in self.calls))

    def test_changed_scope_invalidates_the_batch(self):
        self.after = self.rows[:-1]
        with self.assertRaisesRegex(q.QueryError, "STORE_MISMATCH"):
            q.query_chain(ORIGIN, "100", FAKE_ACCESS, {"cw": "101", "bow": "102"}, keyword="Test")


class ProductQueryTests(unittest.TestCase):
    def test_shared_fixtures(self):
        for case in FIXTURES["cases"]:
            with self.subTest(case=case["name"]):
                result, service = run_case(case)
                paths = [p for p, _, _ in service.calls]
                selector = "/Account/LoadSubStoresWithGradeDDLJson"
                branch = "selector" in service.options and len(service.options["selector"]) <= 1
                if branch:
                    self.assertFalse(any(p in paths for p in ("/Home", "/Dashboard", "/Dashboard/Retail", "/Setting/Info")))
                if "error" in case:
                    self.assertEqual(result, {"error": case["error"]})
                    if "selector" in service.options:
                        self.assertNotIn("/Product/FindProduct", paths)
                else:
                    self.assertEqual([p["id"] for p in result["products"]], case["expectedIds"])
                    self.assertEqual(result["complete"], case["complete"])
                    known = "productIds" in case["input"]
                    check = selector if branch else "/Setting/Info"
                    self.assertEqual(paths.count(check), 1 if known else 2)
                    if not known and result["search"]["totalRecord"]:
                        self.assertEqual(paths.count("/Product/LoadProductSummary"), 2)
                        self.assertLess(paths.index(check), paths.index("/Product/LoadProductsByPage"))
                        self.assertLess(paths.index("/Product/LoadProductsByPage"), len(paths) - 1 - paths[::-1].index(check))
                    for product in result["products"]:
                        self.assertNotIn("buyPrice", product)
                        self.assertNotIn("RetailPrice", product)
                        src = next(p for p in service.products if p["id"] == product["id"])
                        for field in ("stock", "baseUnitName", "noStock", "ignoreStock", "isEnableVirtualStock"):
                            self.assertEqual(product[field], src.get(field))
                        if product["id"] == "321":
                            self.assertEqual(product["sellPrice"], 0)
                            self.assertEqual(product["stock"], 0)
                        if product["id"] == "322":
                            self.assertIsNone(product["sellPrice"])
                            self.assertIsNone(product["stock"])
                self.assertTrue(service.calls)
                self.assertEqual(sum(path == "/account/SignIn" for path, _, _ in service.calls), 1)
                self.assertFalse(any("Save" in path or "Delete" in path or "Update" in path for path, _, _ in service.calls))

    def test_batched_detail_reads_are_fresh_and_stay_bound_to_each_record(self):
        products = [dict(p) for p in FIXTURES["products"]]
        service = Service({"products": products})
        service.signed_in = True
        first = q.query_products(ORIGIN, "100", keyword="测试 Box", page_size=10, opener=service)
        self.assertEqual(len(first["products"]), 11)
        self.assertEqual(sum(path == "/Product/FindProduct" for path, _, _ in service.calls), 11)
        products[0].update(stock=6, sellPrice=10)
        second = q.query_products(ORIGIN, "100", barcode="0000", opener=service)
        self.assertEqual([(p["stock"], p["sellPrice"]) for p in second["products"]], [(6, 10)])
        self.assertEqual(first["products"][0]["stock"], 0)

    def test_owned_connection_reuses_cookies_drains_redirects_and_closes(self):
        service, opened = Service(), []

        class Connection:
            def __init__(self, host, timeout):
                self.url = "https://" + host
                self.pending, self.closed = None, False
                opened.append(self)

            def request(self, method, path, data, headers):
                if self.pending is not None and self.pending.body:
                    raise AssertionError("previous response not drained")
                headers = {k.lower(): v for k, v in headers.items()}
                if path != "/account/signin" and headers.get("cookie") != "test=fake":
                    raise AssertionError("synthetic cookie missing")
                req = urllib.request.Request(self.url + path, data, method=method)
                response = service.open(req, 25)
                fields = email.message.Message()
                for key, value in response.headers.items():
                    fields[key] = value
                if path == "/account/signin":
                    fields["Set-Cookie"] = "test=fake; Path=/; Secure"
                if headers["accept-encoding"] == "gzip":
                    fields["Content-Encoding"] = "gzip"
                    response.body = gzip.compress(response.body)
                response.headers = fields
                self.pending = response

            def getresponse(self):
                response = self.pending
                def consume(size):
                    body, response.body = response.body[:size], response.body[size:]
                    return body
                response.read = consume
                return response

            def close(self):
                self.closed = True

        with patch.object(q.urllib.request, "getproxies", return_value={}), patch.object(q.http.client, "HTTPSConnection", Connection):
            result = q.query_products(ORIGIN, "100", keyword="测试", credentials=FAKE_ACCESS)
            self.assertEqual(len(result["products"]), 11)
            self.assertEqual(len(opened), 1)
            self.assertTrue(opened[0].closed)
            service.options["wrongStore"] = True
            with self.assertRaisesRegex(q.QueryError, "STORE_MISMATCH"):
                q.query_products(ORIGIN, "100", keyword="测试", credentials=FAKE_ACCESS)
            self.assertEqual(len(opened), 2)
            self.assertTrue(opened[1].closed)

    def test_idle_socket_is_closed_before_send_and_failed_post_is_not_replayed(self):
        with patch.object(q.urllib.request, "getproxies", return_value={}), \
                patch.object(q.http.client, "HTTPSConnection") as make:
            client = q.Session(ORIGIN, "100", keep_alive=True)
            self.addCleanup(client.close)
            conn = make.return_value
            client.opener.last_use = q.time.monotonic() - 60
            conn.request.side_effect = OSError("disconnected")
            with self.assertRaisesRegex(q.QueryError, "TRANSPORT_OR_RESPONSE"):
                client.request("/Product/FindProduct", {"productId": "101"})
            self.assertEqual([call[0] for call in conn.method_calls], ["close", "request"])

    def test_response_limit_also_applies_after_decompression_and_proxies_are_preserved(self):
        response = Response(ORIGIN, "", headers={"Content-Encoding": "gzip"})
        with patch.object(q, "MAX_BODY", 256):
            response.body = gzip.compress(b"x" * 257)
            with self.assertRaisesRegex(q.QueryError, "RESPONSE_TOO_LARGE"):
                q._read_body(response)
        with patch.object(q.urllib.request, "getproxies", return_value={"https": "http://proxy.example.test"}):
            client = q.Session(ORIGIN, "100", keep_alive=True)
            self.assertIsInstance(client.opener, urllib.request.OpenerDirector)
            client.close()

    def test_project_map_and_parallel_cli_preserve_order_scope_and_partial_failures(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(q.os.environ, {}, clear=True):
            path = Path(temp) / "stores.json"
            path.write_text(json.dumps({"origin": "https://example.pospal.cn", "stores": {"a": "100", "b": "200", "c": "300"}}))
            (Path(temp) / ".env").write_text("pospal_a_username=FAKE-A\npospal_a_password=FAKE-PASSWORD\n"
                                             "pospal_b_username=FAKE-B\npospal_b_password=FAKE-PASSWORD")
            args = ["--project-dir", temp, "--store-map", path.name, "--store", "b", "--store", "a", "--keyword", "样本"]
            ready = threading.Barrier(2, timeout=3)

            def lookup(origin, store, *args, credentials, discounts):
                self.assertTrue(discounts)
                self.assertEqual(origin, "https://example.pospal.cn")
                self.assertEqual(credentials["account"], {"100": "FAKE-A", "200": "FAKE-B"}[store])
                ready.wait()
                if store == "100":
                    raise q.QueryError("ACCESS_OR_SESSION")
                return {"verified": True, "complete": True, "products": [{"stock": 0}]}

            with patch.object(q, "query_products", side_effect=lookup) as query, contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(q.main(args), 1)
            self.assertEqual(query.call_count, 2)
            self.assertNotIn("FAKE-", out.getvalue())
            result = json.loads(out.getvalue())
            self.assertFalse(result["verified"])
            self.assertFalse(result["complete"])
            self.assertEqual(list(result["stores"]), ["b", "a"])
            self.assertEqual(result["stores"]["a"]["error"], "ACCESS_OR_SESSION")
            self.assertNotIn("products", result["stores"]["a"])
            self.assertEqual(result["stores"]["b"]["products"][0]["stock"], 0)
            for complete in (True, False):
                with patch.object(q, "query_products", return_value={"verified": True, "complete": complete}), contextlib.redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(q.main(args), 0 if complete else 2)
                self.assertEqual(json.loads(out.getvalue())["complete"], complete)

    def test_invalid_store_configuration_fails_before_network_or_credential_resolution(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(q.os.environ, {}, clear=True), patch.object(q, "resolve_credentials") as access:
            path = Path(temp) / "stores.json"
            args = ["--store-map", str(path), "--store", "a", "--keyword", "样本"]
            for body in ('{"a":"100","a":"200"}', '{"a":"100","b":"100"}', '{"b":"200"}', '{"a":100}', '{"a":""}'):
                path.write_text('{"origin":"https://example.pospal.cn","stores":' + body + '}')
                with self.assertRaisesRegex(q.QueryError, "STORE_MAP"):
                    q.main(args)
            path.write_text('{"origin":"https://example.pospal.cn","stores":{"a":"100","b":"200"}}')
            for extra in (["--store", "a"], ["--expected-user-id", "100"], ["--origin", ORIGIN], ["--store", "b", "--product-id", "123"]):
                with self.assertRaises(q.QueryError):
                    q.main(args + extra)
            path.write_text('{"origin":"https://example.pospal.cn.other.test","stores":{"a":"100"}}')
            with self.assertRaisesRegex(q.QueryError, "ORIGIN"):
                q.main(args)
            access.assert_not_called()

    def test_access_formats_precedence_and_conflicts(self):
        text = '\ufeffpospal_shop_username=000123\npospal_shop_password="FAKE=a:b：c#d"'
        options = {"block": "shop", "runtime": {}, "local_texts": [text]}
        self.assertEqual(q.resolve_credentials(**options)["password"], "FAKE=a:b：c#d")
        self.assertEqual(q.resolve_credentials(**{**options, "runtime": {"pospal_shop_password": "FAKE-RUNTIME"}})["password"], "FAKE-RUNTIME")
        self.assertEqual(q.resolve_credentials(**{**options, "bindings": {"pospal_shop_password": "FAKE-BOUND"}})["password"], "FAKE-BOUND")
        with self.assertRaises(q.QueryError):
            q.resolve_credentials(**{**options, "local_texts": [text + "\n[shop]\n密码=FAKE-DUPLICATE"]})
        with self.assertRaises(q.QueryError):
            q.resolve_credentials(**{**options, "runtime": {"shop.password": "FAKE-A", "pospal_shop_password": "FAKE-B"}})
        with self.assertRaises(q.QueryError):
            q.resolve_credentials(**options, denied=True)
        legacy = "[门店测试]\n账号：0007\n门店密码：'FAKE=x:y'"
        self.assertEqual(q.resolve_credentials("门店测试", runtime={}, local_texts=[legacy])["account"], "0007")

    def test_invalid_input_precedes_requests_and_borrowed_identity_is_retained(self):
        service = Service()
        with self.assertRaises(q.QueryError):
            q.query_products(ORIGIN, "100", product_ids=["invalid"], opener=service)
        self.assertEqual(service.calls, [])
        service.signed_in = True
        result = q.query_products(ORIGIN, "100", product_ids=["321"], opener=service)
        self.assertEqual(result["products"][0]["sellPrice"], 0)
        self.assertFalse(any("signin" in path.lower() for path, _, _ in service.calls))

    def test_foreign_and_write_routes_never_reach_transport(self):
        service = Service()
        session = q.Session(ORIGIN, "100", service)
        for url in ("https://wrong.example.test/Setting/Info", "/Product/SaveProduct", "/Setting/Info#fragment"):
            with self.assertRaises(q.QueryError):
                session.request(url)
        self.assertEqual(service.calls, [])
        with self.assertRaises(q.QueryError):
            q.Session(ORIGIN, "100", urllib.request.build_opener())
        q.Session(ORIGIN, "100", urllib.request.build_opener(q.NoRedirect())).close()

    def test_discount_failure_with_borrowed_identity_does_not_relogin_or_reveal_response(self):
        thread = threading.get_ident()
        calls = []

        class Borrowed(Service):
            def open(self, request, timeout):
                path = urllib.parse.urlsplit(request.full_url).path
                if path.startswith(("/Promotion/", "/Customer/")):
                    calls.append((path,threading.get_ident()))
                    return Response(request.full_url, "FAKE-PRIVATE-RESPONSE", 403)
                return super().open(request,timeout)

        service = Borrowed()
        service.signed_in = True
        data = q.query_products(ORIGIN, "100", product_ids=["321"], opener=service, discounts=True)
        self.assertEqual(calls, [("/Promotion/LoadPromotionsByPage",thread)])
        self.assertTrue(data["verified"])
        self.assertFalse(data["complete"])
        self.assertEqual(data["products"][0]["sellPrice"], 0)
        self.assertNotIn("FAKE-PRIVATE",json.dumps(data))
        self.assertFalse(any("signin" in path.lower() for path,_,_ in service.calls))

    def test_transport_failure_is_once_sanitized_and_oversize_is_rejected(self):
        class Broken:
            calls = 0
            def open(self, request, timeout):
                self.calls += 1
                raise OSError("FAKE-PRIVATE-DETAIL")
        broken = Broken()
        with self.assertRaises(q.QueryError) as caught:
            q.Session(ORIGIN, "100", broken).request("/Setting/Info")
        self.assertEqual(caught.exception.code, "TRANSPORT_OR_RESPONSE")
        self.assertNotIn("FAKE-PRIVATE-DETAIL", str(caught.exception))
        self.assertEqual(broken.calls, 1)
        class Large:
            def open(self, request, timeout):
                return Response(request.full_url, "x" * (8 * 1024 * 1024 + 1))
        with self.assertRaises(q.QueryError) as caught:
            q.Session(ORIGIN, "100", Large()).request("/Setting/Info")
        self.assertEqual(caught.exception.code, "RESPONSE_TOO_LARGE")

    def test_cli_help_and_errors_do_not_expose_argument_values(self):
        cli = str(ROOT / "scripts/query_products.py")
        help_result = subprocess.run([sys.executable, "-B", cli, "--help"], capture_output=True, text=True, env={})
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("--barcode", help_result.stdout)
        self.assertIn("p9-pospal first", help_result.stdout)
        self.assertIn("update check or upgrade fails", " ".join(help_result.stdout.split()))
        bad = subprocess.run([sys.executable, "-B", cli, "--password=FAKE-PRIVATE-INPUT"], capture_output=True, text=True, env={})
        self.assertEqual(bad.returncode, 1)
        self.assertNotIn("FAKE-PRIVATE-INPUT", bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stderr)["error"], "ARGUMENTS")


if __name__ == "__main__":
    if sys.argv[1:] == ["--parity-json"]:
        print(json.dumps([{"name": case["name"], "result": run_case(case)[0]} for case in FIXTURES["cases"]], ensure_ascii=False))
    else:
        unittest.main()
