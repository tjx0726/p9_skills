"""Synthetic regression tests; no account connections or calendar writes."""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_rota", ROOT / "scripts/check_rota.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "tests/example-audit.json").read_text())

    def test_split_shift_and_unknown_hours_wfh_match(self):
        self.assertTrue(checker.audit(self.data)["supplied_rows_match"])

    def test_missing_segment(self):
        self.data["actual"].pop(1)
        result = checker.audit(self.data)
        self.assertEqual(result["missing"][0]["location"], "RR")

    def test_duplicate_active_event_with_different_id(self):
        extra = deepcopy(self.data["actual"][0])
        extra["event_id"] = "another-persisted-id"
        self.data["actual"].append(extra)
        self.assertEqual(checker.audit(self.data)["unexpected"][0]["count"], 1)

    def test_duplicate_pagination_identity_is_invalid_input(self):
        self.data["actual"].append(deepcopy(self.data["actual"][0]))
        with self.assertRaisesRegex(ValueError, "Repeated readback"):
            checker.audit(self.data)

    def test_equal_counts_do_not_hide_wrong_colour(self):
        self.data["actual"][1]["colour"] = "#ffffff"
        result = checker.audit(self.data)
        self.assertEqual(result["expected_count"], result["actual_count"])
        self.assertFalse(result["supplied_rows_match"])
        self.assertEqual(len(result["missing"]), 1)

    def test_wrong_minutes_detected(self):
        self.data["actual"][0]["end"] = "2030-12-14T16:00:00+00:00"
        self.assertFalse(checker.audit(self.data)["supplied_rows_match"])

    def test_title_retention_is_checked(self):
        self.data["actual"][0]["title"] = "Alex"
        self.assertFalse(checker.audit(self.data)["supplied_rows_match"])

    def test_wrong_store_is_detected(self):
        self.data["actual"][0]["calendar_id"] = "example-rr"
        self.assertFalse(checker.audit(self.data)["supplied_rows_match"])

    def test_closure_has_no_expected_shifts(self):
        self.data["expected"] = []
        self.assertEqual(len(checker.audit(self.data)["unexpected"]), 3)

    def test_out_of_window_rejected(self):
        self.data["actual"][0]["date"] = "2030-11-30"
        with self.assertRaisesRegex(ValueError, "outside the authorised window"):
            checker.audit(self.data)

    def test_incomplete_coverage_rejected(self):
        self.data["coverage_complete"] = False
        with self.assertRaisesRegex(ValueError, "Complete calendar coverage"):
            checker.audit(self.data)

    def test_unmapped_event_prevents_match(self):
        self.data["unmapped_events"] = ["unparsed-active-event"]
        self.assertFalse(checker.audit(self.data)["supplied_rows_match"])

    def test_protected_exception_changed(self):
        self.data["protected_after"]["example-history"]["title"] = "Changed"
        self.assertEqual(checker.audit(self.data)["protected_changed"], ["example-history"])

    def test_missing_protection_reported_unverified(self):
        del self.data["protected_before"], self.data["protected_after"]
        self.assertEqual(checker.audit(self.data)["protected_check"], "unverified")

    def test_partial_protection_rejected(self):
        del self.data["protected_after"]
        with self.assertRaisesRegex(ValueError, "both protection"):
            checker.audit(self.data)

    def test_wfh_end_is_exclusive(self):
        self.data["actual"][2]["end"] = self.data["actual"][2]["start"]
        with self.assertRaisesRegex(ValueError, "exclusive next-day"):
            checker.audit(self.data)

    def test_naive_timestamp_rejected(self):
        self.data["actual"][0]["start"] = "2030-12-14T12:00:00"
        with self.assertRaisesRegex(ValueError, "explicit UTC offset"):
            checker.audit(self.data)

    def test_summer_offset_and_spring_gap(self):
        self.data["window"] = {"start":"2030-01-01", "end":"2031-01-01"}
        row = deepcopy(self.data["expected"][0])
        for day, offset, valid in [("2030-07-01", "+01:00", True),
                                   ("2030-07-01", "+00:00", False),
                                   ("2030-03-31", "+00:00", False)]:
            row.update(date=day, start=f"{day}T01:30:00{offset}", end=f"{day}T04:00:00{offset}")
            self.data["expected"] = [deepcopy(row)]
            self.data["actual"] = [dict(row, event_id="summer-example")]
            if valid:
                self.assertTrue(checker.audit(self.data)["supplied_rows_match"])
            else:
                with self.assertRaisesRegex(ValueError, "valid local time and offset"):
                    checker.audit(self.data)

    def test_stephen_alias_does_not_rename_title(self):
        self.data["expected"][0]["employee"] = "Steven"
        self.data["expected"][1]["employee"] = "Steven"
        self.data["actual"][0]["employee"] = "Stephen"
        self.data["actual"][1]["employee"] = "Steven"
        self.assertTrue(checker.audit(self.data)["supplied_rows_match"])

    def test_invalid_expected_colours(self):
        self.data["expected"][2]["colour"] = "#112233"
        with self.assertRaisesRegex(ValueError, "distinct colours"):
            checker.audit(self.data)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "audit.json"
            for expected_code in (0, 1, 2):
                if expected_code == 1:
                    self.data["actual"].pop()
                elif expected_code == 2:
                    self.data["coverage_complete"] = False
                path.write_text(json.dumps(self.data))
                result = subprocess.run([sys.executable, str(ROOT / "scripts/check_rota.py"), str(path)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, expected_code, result.stderr)
                self.assertIsInstance(json.loads(result.stdout), dict)


if __name__ == "__main__":
    unittest.main()
