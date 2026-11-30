import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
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
            return answer({"successed": True, "msg": "https://wrong.example.test/Home" if self.options.get("foreignRoute") else "/Home"})
        if not self.signed_in:
            return answer("", 302, {"Location": "/account/signin"})
        if path == "/Home":
            return answer("", 302, {"Location": self.options.get("landingRedirect", "/Dashboard")})
        if path == "/Dashboard":
            return answer("", 302, {"Location": "/Dashboard/Retail"})
        if path == "/Dashboard/Retail":
            return answer("<html>Dashboard</html>")
        if path == "/Setting/Info":
            return answer("<script>var userId = '%s';</script>" % ("200" if self.options.get("wrongStore") else "100"))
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
            return answer({"successed": True, "product": {**product, **self.options.get("productFields", {})}})
        raise AssertionError("unexpected synthetic route")


def run_case(case):
    service = Service(case.get("options"))
    inputs = {"product_ids" if key == "productIds" else "page_size" if key == "pageSize" else "max_pages" if key == "maxPages" else key: value for key, value in case["input"].items()}
    try:
        result = q.query_products(ORIGIN, "100", credentials=FAKE_ACCESS, opener=service, **inputs)
        result.pop("queriedAt")
        return result, service
    except q.QueryError as error:
        return {"error": error.code}, service


class ProductQueryTests(unittest.TestCase):
    def test_shared_fixtures(self):
        for case in FIXTURES["cases"]:
            with self.subTest(case=case["name"]):
                result, service = run_case(case)
                if "error" in case:
                    self.assertEqual(result, {"error": case["error"]})
                else:
                    self.assertEqual([p["id"] for p in result["products"]], case["expectedIds"])
                    self.assertEqual(result["complete"], case["complete"])
                    for product in result["products"]:
                        self.assertNotIn("buyPrice", product)
                        self.assertNotIn("RetailPrice", product)
                        if product["id"] == "321":
                            self.assertEqual(product["sellPrice"], 0)
                        if product["id"] == "322":
                            self.assertIsNone(product["sellPrice"])
                self.assertTrue(service.calls)
                self.assertEqual(sum(path == "/account/SignIn" for path, _, _ in service.calls), 1)
                self.assertFalse(any("Save" in path or "Delete" in path or "Update" in path for path, _, _ in service.calls))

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
        bad = subprocess.run([sys.executable, "-B", cli, "--password=FAKE-PRIVATE-INPUT"], capture_output=True, text=True, env={})
        self.assertEqual(bad.returncode, 1)
        self.assertNotIn("FAKE-PRIVATE-INPUT", bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stderr)["error"], "ARGUMENTS")


if __name__ == "__main__":
    if sys.argv[1:] == ["--parity-json"]:
        print(json.dumps([{"name": case["name"], "result": run_case(case)[0]} for case in FIXTURES["cases"]], ensure_ascii=False))
    else:
        unittest.main()
