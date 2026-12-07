import contextlib
import datetime
import io
import os
import unittest
from typing import Dict, List

from value_acceptance_check.checks import evaluate
from value_acceptance_check.cli import main
from value_acceptance_check.model import COLUMNS, InputError, load_rows
from value_acceptance_check.rules import add_months

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE: Dict[str, str] = {
    "casefile_id": "CF-1", "offer_type": "VA", "offer_date": "2026-07-31", "note_date": "2026-09-15", "units": "1", "property_type": "sfr",
    "occupancy": "principal", "loan_feature": "", "purchase_price": "400000.00", "estimated_value": "410000.00", "du_recommendation": "approve_eligible",
    "underwriting": "du", "gift_of_equity": "no", "appraisal_obtained": "no", "subject_rental_income_used": "no", "sfc_delivered": "801", "property_data_date": ""}


def table(*changes: Dict[str, str]) -> bytes:
    lines = [",".join(COLUMNS)]
    for c in changes:
        merged = dict(BASE)
        merged.update(c)
        lines.append(",".join(merged[k] for k in COLUMNS))
    return "".join(x + chr(10) for x in lines).encode("utf-8")


def codes(change: Dict[str, str], rule: str = "calendar") -> List[str]:
    return [c for c, _ in evaluate(load_rows(table(change))[0], rule)]


def pd(**more: str) -> Dict[str, str]:
    d = {"offer_type": "VA+PD", "sfc_delivered": "774", "property_data_date": "2026-08-20"}
    d.update(more)
    return d


def run(args: List[str]) -> List[object]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(args)
    return [code, out.getvalue(), err.getvalue()]


class ValueAcceptanceTests(unittest.TestCase):
    def test_clean_file_exits_zero(self) -> None:
        self.assertEqual(codes({}), [])
        self.assertEqual(codes(pd()), [])
        self.assertEqual(codes(pd(occupancy="investment", subject_rental_income_used="no")), [])
        code, out, err = run([os.path.join(ROOT, "samples", "clean.csv")])
        self.assertEqual((code, err), (0, ""))
        self.assertTrue(out.endswith("rows: 3, findings: 0" + chr(10)))

    def test_ineligible_reason_codes(self) -> None:
        cases = [({"units": "2"}, "units-2-4"), ({"units": "4"}, "units-2-4"), ({"property_type": "coop"}, "coop"), ({"property_type": "manufactured"}, "manufactured"),
                 ({"loan_feature": "proposed_construction"}, "proposed-construction"), ({"loan_feature": "construction_to_perm"}, "construction-to-perm"),
                 ({"loan_feature": "homestyle"}, "homestyle"), ({"loan_feature": "leasehold"}, "leasehold"), ({"loan_feature": "tx_50a6"}, "tx-50a6"),
                 ({"loan_feature": "resale_restricted"}, "resale-restricted"), ({"loan_feature": "affordable_ltv"}, "affordable-ltv"),
                 ({"gift_of_equity": "yes"}, "gift-of-equity"), ({"du_recommendation": "ineligible"}, "du-ineligible"), ({"underwriting": "manual"}, "manual-underwriting")]
        for change, want in cases:
            with self.subTest(code=want):
                self.assertEqual(codes(change), [want])
        self.assertEqual(codes({"loan_feature": "homestyle;leasehold", "units": "3"}), ["units-2-4", "homestyle", "leasehold"])
        code, out, err = run([os.path.join(ROOT, "samples", "ineligible.csv")])
        self.assertEqual((code, err), (1, ""))
        self.assertTrue(out.endswith("rows: 3, findings: 7" + chr(10)))
        self.assertIn(" CF-201 gift-of-equity error: gift of equity" + chr(10), out)

    def test_dollar_limit(self) -> None:
        self.assertEqual(codes({"purchase_price": "999999.99", "estimated_value": "999999.99"}), [])
        self.assertEqual(codes({"purchase_price": "1000000.00", "estimated_value": "950000.00"}), ["value-limit"])
        self.assertEqual(codes({"purchase_price": "900000.00", "estimated_value": "1050000.00"}), ["value-limit"])
        self.assertEqual(codes({"purchase_price": "1000000.00", "estimated_value": "999999.99"}), ["value-limit"])
        self.assertEqual(codes({"purchase_price": "", "estimated_value": "1000000"}), ["value-limit"])
        self.assertEqual(codes({"purchase_price": "", "estimated_value": "300000"}), [])

    def test_appraisal_and_rental_blockers(self) -> None:
        self.assertEqual(codes({"appraisal_obtained": "yes"}), ["appraisal-obtained"])
        self.assertEqual(codes(pd(appraisal_obtained="yes")), ["appraisal-obtained"])
        for occupancy in ("principal", "second_home", "investment"):
            self.assertEqual(codes({"subject_rental_income_used": "yes", "occupancy": occupancy}), ["rental-income-used"])
        self.assertEqual(codes(pd(subject_rental_income_used="yes", occupancy="principal")), [])
        self.assertEqual(codes(pd(subject_rental_income_used="yes", occupancy="second_home")), [])
        self.assertEqual(codes(pd(subject_rental_income_used="yes", occupancy="investment")), ["rental-income-used"])
        self.assertEqual(codes({"appraisal_obtained": "yes", "subject_rental_income_used": "yes"}), ["appraisal-obtained", "rental-income-used"])

    def test_offer_age_calendar_and_days120(self) -> None:
        self.assertEqual(codes({"note_date": "2026-11-30"}), [])
        self.assertEqual(codes({"note_date": "2026-12-01"}), ["offer-age"])
        self.assertEqual(codes({"offer_date": "2026-10-31", "note_date": "2027-02-28"}), [])
        self.assertEqual(codes({"offer_date": "2026-10-31", "note_date": "2027-03-01"}), ["offer-age"])
        self.assertEqual(codes({"note_date": "2026-11-28"}, "days120"), [])
        self.assertEqual(codes({"note_date": "2026-11-29"}, "days120"), ["offer-age"])
        self.assertEqual(add_months(datetime.date(2026, 10, 31), 4), datetime.date(2027, 2, 28))
        self.assertEqual(add_months(datetime.date(2027, 10, 31), 4), datetime.date(2028, 2, 29))
        self.assertEqual(add_months(datetime.date(2026, 9, 30), 4), datetime.date(2027, 1, 30))
        code, out, err = run(["--month-rule", "days120", os.path.join(ROOT, "samples", "age.csv")])
        self.assertEqual(code, 1)
        self.assertIn("plus 120 days under the days120 rule", out)
        code, out, err = run([os.path.join(ROOT, "samples", "age.csv"), "--month-rule", "calendar"])
        self.assertIn("plus 4 calendar months under the calendar rule", out)

    def test_delivery_code_and_property_data(self) -> None:
        self.assertEqual(codes({"sfc_delivered": ""}), ["sfc-code"])
        self.assertEqual(codes({"sfc_delivered": "774"}), ["sfc-code"])
        self.assertEqual(codes(pd(sfc_delivered="801")), ["sfc-code"])
        self.assertEqual(codes(pd(sfc_delivered="")), ["sfc-code"])
        self.assertEqual(codes(pd(property_data_date="")), ["property-data-missing"])
        self.assertEqual(codes(pd(property_data_date="2026-09-15")), [])
        self.assertEqual(codes(pd(property_data_date="2026-09-16")), ["property-data-after-note"])
        self.assertEqual(codes(pd(offer_date="2027-08-01", note_date="2027-08-20")), [])
        self.assertEqual(codes(pd(offer_date="2027-08-01", note_date="2027-08-21")), ["property-data-stale"])
        self.assertEqual(codes({"property_data_date": "2020-01-01"}), [])

    def test_bad_input(self) -> None:
        good = table({})
        self.assertEqual(len(load_rows(good)), 1)
        self.assertRaises(InputError, load_rows, good.replace(b"casefile_id", b"id"))
        self.assertRaises(InputError, load_rows, good + good)
        self.assertRaises(InputError, load_rows, b"")
        self.assertRaises(InputError, load_rows, ",".join(COLUMNS).encode("utf-8") + bytes([10]))
        self.assertRaises(InputError, load_rows, good + b"CF-2,VA" + bytes([10]))
        self.assertRaises(InputError, load_rows, bytes([255]))
        self.assertRaises(InputError, load_rows, good + bytes(2000000))
        for change in ({"offer_type": "VA2"}, {"offer_date": "2026-02-30"}, {"note_date": "2026-07-30"}, {"units": "5"}, {"units": "0"}, {"property_type": "yurt"},
                       {"occupancy": "other"}, {"loan_feature": "homestyle;homestyle"}, {"loan_feature": "tiny"}, {"purchase_price": "1.234"}, {"purchase_price": "-5"},
                       {"estimated_value": ""}, {"estimated_value": "0"}, {"estimated_value": "1e3"}, {"du_recommendation": "approve"}, {"gift_of_equity": "Yes"},
                       {"sfc_delivered": "80"}, {"property_data_date": "2026-8-1"}, {"casefile_id": ""}, {"casefile_id": "a b"}, {"offer_date": "1999-01-01", "note_date": "1999-02-01"}):
            with self.subTest(change=change):
                self.assertRaises(InputError, load_rows, table(change))

    def test_cli(self) -> None:
        expected = "error: expected [--month-rule calendar|days120] CASEFILES_CSV" + chr(10)
        for args in ([], [""], ["--x", "a.csv"], ["--month-rule"], ["--month-rule", "weeks", "a.csv"], ["a.csv", "b.csv"], ["--month-rule", "days120"]):
            with self.subTest(args=args):
                self.assertEqual(run(args), [2, "", expected])
        code, out, err = run([os.path.join(ROOT, "samples", "bad_header.csv")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("error: ") and "the header must be exactly casefile_id,offer_type" in err)
        self.assertEqual(run([os.path.join(ROOT, "samples", "missing.csv")])[0], 2)
        for name, want in (("clean", 0), ("ineligible", 1), ("limit", 1), ("exercise", 1), ("age", 1), ("property_data", 1)):
            code, out, err = run([os.path.join(ROOT, "samples", name + ".csv")])
            self.assertEqual((code, err), (want, ""), name)
            self.assertTrue(all(32 <= ord(c) < 127 or c == chr(10) for c in out))


if __name__ == "__main__":
    unittest.main()
