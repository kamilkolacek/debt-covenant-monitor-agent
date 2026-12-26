"""Stage 4 tests: the forecast roll-forward and the cure sizing.

Run with:  python3 -m unittest discover tests -v

    Test 7  the base case passes every forecast quarter; the downside breaches
            at Jun 30, 2027, with a cure of $3,673,062 or a paydown of $11,937,450
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from covenant_monitor.calc import covenant_figures
from covenant_monitor.data import (DATA_DIR, load_adjustments, load_cash_and_capex,
                                   load_debt_schedule, load_forecast, load_trial_balances,
                                   quarter_ends, read_csv)
from covenant_monitor.forecast import (actual_quarter_record, forecast_flags, roll_forward,
                                       step_downs_soon, window_ebitda)
from covenant_monitor.review import load_approved
from covenant_monitor.terms import load_terms

REPO = Path(__file__).resolve().parent.parent
SAMPLE_APPROVED = REPO / "examples" / "sample-run" / "approved_adjustments.csv"
BALANCES, _ = load_trial_balances()
DEBT, CASH, TERMS = load_debt_schedule(), load_cash_and_capex(), load_terms()
ADJUSTMENTS, CALLS, FORECAST = load_adjustments(), load_approved(SAMPLE_APPROVED), load_forecast()


def path(scenario):
    return roll_forward(BALANCES, DEBT, CASH, ADJUSTMENTS, CALLS, FORECAST, TERMS, "2026-09-30", scenario)


BASE, DOWNSIDE = path("base"), path("downside")


class TestForecastLeverage(unittest.TestCase):
    """Test 7."""

    def test_7a_leverage_matches_the_forecast_answer_key(self):
        key = read_csv(DATA_DIR / "answer_key_forecast.csv")
        ours = {(p["scenario"], p["period_end"]): p for p in BASE + DOWNSIDE}
        self.assertEqual(len(key), len(ours))
        for k in key:
            p = ours[(k["scenario"], k["period_end"])]
            lev = p["results"]["LEV"]
            with self.subTest(scenario=k["scenario"], period=k["period_end"]):
                self.assertAlmostEqual(p["adj_ebitda_ltm"], float(k["adj_ebitda_ltm"]), places=2)
                self.assertAlmostEqual(p["net_debt"], float(k["net_debt"]), places=2)
                self.assertAlmostEqual(lev["actual"], float(k["leverage"]), places=4)
                self.assertEqual(lev["limit"], float(k["max_leverage"]))
                self.assertEqual(lev["status"], k["status"])
                self.assertEqual(f"{lev['headroom_pct']:.1f}", k["headroom_pct"])

    def test_7b_base_case_breaches_nothing(self):
        for p in BASE:
            for c, r in p["results"].items():
                with self.subTest(period=p["period_end"], covenant=c):
                    self.assertNotEqual(r["status"], "breach")
            self.assertEqual(p["cure_needed"], 0.0)

    def test_7c_downside_breaches_at_jun_30_2027_with_cure_or_paydown(self):
        first = next(p for p in DOWNSIDE if p["results"]["LEV"]["status"] == "breach")
        self.assertEqual(first["period_end"], "2027-06-30")
        self.assertEqual(first["results"]["LEV"]["limit"], 3.25)   # the step-down
        self.assertEqual(round(first["cure_needed"]), 3_673_062)
        self.assertEqual(first["paydown_needed"], 11_937_450.00)

    def test_a_cure_carries_into_the_next_test_period(self):
        """Sep 30, 2027 on its own needs 5,823,077 (190,525,000 / 3.25 - 52,800,000).
        The Jun 30 cure still counts there, so only the rest is new."""
        jun, sep = DOWNSIDE[2], DOWNSIDE[3]
        self.assertEqual(round(jun["cure_needed"] + sep["cure_needed"]), 5_823_077)
        self.assertFalse(sep["too_many_cures"])   # two cures in four quarters is allowed

    def test_a_paydown_carries_forward_too(self):
        """After 11,937,450 less debt at Jun 30, Sep 30 needs 6,987,550 more."""
        self.assertEqual(DOWNSIDE[3]["paydown_needed"], 6_987_550.00)

    def test_the_cure_never_reduces_debt(self):
        for p in DOWNSIDE:
            key = next(r for r in FORECAST if r["scenario"] == "downside" and r["period_end"] == p["period_end"])
            self.assertEqual(p["net_debt"], key["term_loan_principal"] + key["revolver_drawn"]
                             + key["finance_lease_liabilities"] - min(key["unrestricted_cash"], 25e6))


class TestSameMathAsStage2(unittest.TestCase):

    def test_four_actual_quarters_give_the_sep_30_answer(self):
        """The quarter-by-quarter engine, fed four actual quarters and the
        approved pro forma amount, lands on the same 59,712,950.00 as calc.py."""
        records = [actual_quarter_record(BALANCES, DEBT, CASH, ADJUSTMENTS, CALLS, p)
                   for p in quarter_ends(BALANCES)[-4:]]
        pro_forma = sum(a["amount"] for a in ADJUSTMENTS
                        if CALLS[a["adjustment_id"]]["bucket"] == "pro_forma" and a["period_end"] == "2026-09-30")
        stage2 = covenant_figures(BALANCES, DEBT, CASH, "2026-09-30", ADJUSTMENTS, CALLS)["adjusted_ebitda"]
        self.assertEqual(window_ebitda(records, pro_forma), stage2)
        self.assertEqual(stage2, 59_712_950.00)

    def test_forecast_only_starts_from_the_last_actual_quarter(self):
        with self.assertRaises(ValueError):
            roll_forward(BALANCES, DEBT, CASH, ADJUSTMENTS, CALLS, FORECAST, TERMS, "2026-06-30", "base")


class TestForecastFlags(unittest.TestCase):

    def test_step_down_soon(self):
        """Seen from Sep 30, 2026 the Jun 30, 2027 step-down is three quarters
        away, so not flagged; from Dec 31, 2026 it is two away."""
        self.assertEqual(step_downs_soon(TERMS, "2026-09-30"), [])
        self.assertEqual(step_downs_soon(TERMS, "2026-12-31"), [("LEV", "2027-06-30", 3.50, 3.25)])

    def test_flags_for_sep_30_2026(self):
        flags = {(q["flag"], q["item"]) for q in forecast_flags([BASE, DOWNSIDE], [])}
        self.assertIn(("FORECAST_BREACH", "downside LEV"), flags)
        self.assertIn(("FORECAST_BREACH", "downside FCCR"), flags)
        self.assertIn(("CURE_NEEDED", "downside"), flags)
        self.assertIn(("TIGHT", "base LEV"), flags)
        self.assertNotIn(("FORECAST_BREACH", "base LEV"), flags)
        self.assertNotIn(("CURE_NEEDED", "base"), flags)


class TestCommandLine(unittest.TestCase):

    def test_whole_run_writes_forecast_risk(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, "-m", "covenant_monitor", "2026-09-30",
                                "--approved", str(SAMPLE_APPROVED), "--out", d],
                               cwd=REPO, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            rows = read_csv(Path(d) / "2026-09-30" / "forecast_risk.csv")
            self.assertEqual(len(rows), 32)   # 2 scenarios x 4 quarters x 4 covenants
            first = [x for x in rows if x["first_at_risk"] == "yes" and x["covenant_id"] == "LEV"]
            self.assertEqual([(x["scenario"], x["period_end"]) for x in first], [("downside", "2027-06-30")])
            queue = read_csv(Path(d) / "2026-09-30" / "review_queue.csv")
            self.assertEqual(queue[0]["flag"], "FORECAST_BREACH")


if __name__ == "__main__":
    unittest.main()
