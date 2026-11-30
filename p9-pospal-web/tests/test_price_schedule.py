import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import price_schedule as p

FIXTURE = json.loads((ROOT / "tests/price-schedule-fixtures.json").read_text())


def plan():
    return p.prepare_plan(FIXTURE["source"], FIXTURE["scope"], FIXTURE["price"])


class Service:
    def __init__(self, **options):
        self.products = copy.deepcopy(FIXTURE["before"])
        self.options, self.calls, self.rule = options, [], None

    def confirm_store(self):
        self.calls.append("confirm")

    def read_products(self, seeds):
        self.calls.append("products")
        if self.options.get("concurrent"):
            self.products[1]["customerPrices"][0]["price"] = 15
        return copy.deepcopy(self.products)

    def read_rule(self, rule_id):
        self.calls.append("rule")
        assert rule_id == "900"
        return copy.deepcopy(self.rule)

    def post(self, route, form):
        self.calls.append(route)
        if route.endswith("LoadProductPriceScheduleList"):
            return {"successed": True, "view": "existing test-price-operation-01" if self.options.get("duplicate") else "<table></table>"}
        if route.endswith("SaveProductPriceSchedule"):
            fields = {}
            for key, value in form:
                fields.setdefault(key, []).append(value)
            assert fields["rule[assignUserIds][]"] == ["101", "102"]
            assert fields["rule[userId]"] == ["100"]
            items = json.loads(fields["productDiscounts"][0])
            self.rule = {"id": 900, "userId": 100, "assignUserIds": ["101", "102"], "executionType": 0,
                         "remark": fields["rule[remark]"][0], "state": 0, "orderNumber": "TEST-SCHEDULE",
                         "products": [{"productTxtUid": row["productUid"], "presetPrice": float(row["presetPrice"]),
                                       "productCustomerPrices": [{"customerCategoryTxtUid": t["customerCategoryUid"], "price": float(t["price"])} for t in row["productCustomerPrices"]]} for row in items]}
            if self.options.get("save_timeout"):
                raise p.QueryError("TRANSPORT_OR_RESPONSE")
            return {"successed": True, "ruleId": 900}
        if route.endswith("BatchProductPriceSchedule"):
            if not self.options.get("execute_before_timeout"):
                self.rule["state"] = 1
                wanted = plan()
                for product in self.products:
                    if str(product["userId"]) not in wanted["scope"]["assignUserIds"]:
                        continue
                    product["sellPrice"] = 17
                    product["updatedDatetime"] = "after"
                    product["ProductTimingRuleList"][0]["excessAmount"] = 17
                    for tier in product["customerPrices"]:
                        if tier["categoryUid"] in wanted["scope"]["categoryUids"]:
                            tier["price"] = 17
                    if self.options.get("stock_side_effect"):
                        product["stock"] += 1
            if self.options.get("execute_timeout") or self.options.get("execute_before_timeout"):
                raise p.QueryError("TRANSPORT_OR_RESPONSE")
            return {"successed": True}
        raise AssertionError("Unexpected synthetic route")


def run_execution(options=None):
    service = Service(**(options or {}))
    with tempfile.TemporaryDirectory(prefix="p9-price-fake-") as directory:
        journal = Path(directory) / "journal.json"
        try:
            first = p.execute_plan(service, plan(), FIXTURE["before"], journal)
        except p.QueryError as error:
            first = {"error": error.code}
        try:
            second = p.execute_plan(service, plan(), FIXTURE["before"], journal)
        except p.QueryError as error:
            second = {"error": error.code}
        writes = [c for c in service.calls if c.endswith("SaveProductPriceSchedule") or c.endswith("BatchProductPriceSchedule")]
        return {"first": first, "second": second, "writes": writes}


class PriceScheduleTests(unittest.TestCase):
    def test_plan_and_wire_encoding(self):
        prepared = plan()
        self.assertEqual(prepared["productDiscounts"][0]["discount"], "106.25")
        self.assertEqual(prepared["productDiscounts"][0]["presetPrice"], "17.00")
        self.assertEqual([t["price"] for t in prepared["productDiscounts"][0]["productCustomerPrices"]], ["17.00", "17.00", "17.00", "12"])
        self.assertEqual(FIXTURE["source"]["items"][0]["presetPrice"], "16.00")
        fields = urllib.parse.parse_qs(p.save_form(prepared))
        self.assertEqual(fields["rule[assignUserIds][]"], ["101", "102"])
        self.assertEqual(json.loads(fields["productDiscounts"][0])[0]["productUid"], "9223372036854775801")

    def test_scope_conflicts_and_unsupported_rows_stop(self):
        for mutation in ["stores", "duplicate", "discount", "member", "buy", "scheduled"]:
            with self.subTest(mutation=mutation):
                source = copy.deepcopy(FIXTURE["source"])
                if mutation == "stores": source["rule"]["assignUserIds"].append("999")
                if mutation == "duplicate": source["items"].append(copy.deepcopy(source["items"][0]))
                if mutation == "discount": source["items"][0]["tmpIsCustomerDiscount"] = True
                if mutation == "member": source["items"][0]["productCustomerPrices"].pop(0)
                if mutation == "buy": source["items"][0]["presetBuyPrice"] = "99"
                if mutation == "scheduled": source["rule"]["timeType"] = "1"
                with self.assertRaises(p.QueryError): p.prepare_plan(source, FIXTURE["scope"], "17")
        for invalid in ("-1", "NaN", "1.234", "1000000"):
            with self.assertRaises(p.QueryError): p.money(invalid)

    def test_save_execute_and_rerun_are_once_only(self):
        result = run_execution()
        self.assertTrue(result["first"]["executed"])
        self.assertTrue(result["second"]["readOnlyRecovery"])
        self.assertEqual(result["writes"], ["/Product/SaveProductPriceSchedule", "/Product/BatchProductPriceSchedule"])

    def test_uncertain_writes_are_reconciled_without_replay(self):
        saved = run_execution({"save_timeout": True})
        self.assertEqual(saved["first"]["error"], "TRANSPORT_OR_RESPONSE")
        self.assertEqual(saved["second"]["error"], "RECONCILE_REQUIRED")
        self.assertEqual(len(saved["writes"]), 1)
        executed = run_execution({"execute_timeout": True})
        self.assertTrue(executed["first"]["executed"])
        self.assertEqual(len(executed["writes"]), 2)
        pending = run_execution({"execute_before_timeout": True})
        self.assertFalse(pending["first"]["executed"])
        self.assertEqual(len(pending["writes"]), 2)

    def test_unrelated_changes_and_duplicates_are_not_accepted(self):
        self.assertFalse(run_execution({"stock_side_effect": True})["first"]["verified"])
        duplicate = run_execution({"duplicate": True})
        self.assertEqual(duplicate["first"]["error"], "EXISTING_OPERATION")
        self.assertEqual(duplicate["writes"], [])
        concurrent = run_execution({"concurrent": True})
        self.assertEqual(concurrent["first"]["error"], "CONCURRENT_MEMBER_PRICE_CHANGE")
        self.assertEqual(concurrent["writes"], [])

    def test_real_timing_rules_are_not_treated_as_default_echoes(self):
        before = copy.deepcopy(FIXTURE["before"])
        service = Service()
        with tempfile.TemporaryDirectory() as directory:
            p.execute_plan(service, plan(), before, Path(directory) / "journal.json")
        after = service.products
        before[1]["ProductTimingRuleList"][0]["uid"] = "123"
        after[1]["ProductTimingRuleList"][0]["uid"] = "123"
        self.assertFalse(p.verify_products(plan(), before, after)["verified"])

    def test_python_transport_preserves_bracket_arrays_and_large_ids(self):
        class Response:
            status = 200
            headers = {}
            def __init__(self, url): self.url = url
            def geturl(self): return self.url
            def read(self, size): return b'{"successed":true,"uid":9223372036854775801}'
            def __enter__(self): return self
            def __exit__(self, *args): pass
        class Opener:
            def open(self, request, timeout):
                self.fields = urllib.parse.parse_qs(request.data.decode())
                return Response(request.full_url)
        opener = Opener()
        session = p.PriceSession("https://pospal.example.test", "100", opener)
        answer = session.post("/Product/SaveProductPriceSchedule", urllib.parse.parse_qsl(p.save_form(plan())))
        self.assertEqual(opener.fields["rule[assignUserIds][]"], ["101", "102"])
        self.assertEqual(answer["uid"], "9223372036854775801")

    def test_cli_prepares_offline_and_rejects_scope_before_access(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "private-job.json"
            job.write_text(json.dumps({**FIXTURE, "productSeeds": FIXTURE["before"]}))
            command = [sys.executable, "-B", str(ROOT / "scripts/price_schedule.py")]
            prepared = subprocess.run(command + ["--job", str(job)], capture_output=True, text=True)
            self.assertEqual(prepared.returncode, 0)
            self.assertEqual(json.loads(prepared.stdout), plan())
            refused = subprocess.run(command + ["--job", str(job), "--apply", "--journal", str(Path(directory) / "journal.json"),
                "--origin", "https://pospal.example.test", "--store", "synthetic", "--expected-user-id", "999"], capture_output=True, text=True)
            self.assertEqual(refused.returncode, 1)
            self.assertEqual(json.loads(refused.stderr)["error"], "STORE_SCOPE")
            self.assertFalse((Path(directory) / "journal.json").exists())
            invalid = subprocess.run(command + ["--unexpected=private-marker"], capture_output=True, text=True)
            self.assertNotIn("private-marker", invalid.stderr + invalid.stdout)
            self.assertEqual(invalid.returncode, 1)


def parity_results():
    return {"plan": plan(), "form": urllib.parse.parse_qs(p.save_form(plan())), "executions": {
        name: run_execution(options) for name, options in {
            "normal": {}, "save_timeout": {"save_timeout": True}, "execute_timeout": {"execute_timeout": True},
            "execute_before_timeout": {"execute_before_timeout": True}, "stock_side_effect": {"stock_side_effect": True},
            "duplicate": {"duplicate": True}, "concurrent": {"concurrent": True}}.items()}}


if __name__ == "__main__":
    if sys.argv[1:] == ["--parity-json"]: print(json.dumps(parity_results(), ensure_ascii=False))
    else: unittest.main()
