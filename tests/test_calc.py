"""Stage 2 tests: the covenant terms and the covenant math.

Run with:  python3 -m unittest discover tests -v

    Test 2  covenant_terms.csv matches the agreement excerpt: every limit,
            step-down date and cap
    Test 6  Sep 30, 2026 Adjusted EBITDA is $59,712,950.00, net debt is
            $180,175,000.00, and every covenant result for Q4 2025 to Q3 2026
            matches the answer key, using the reviewed and approved sample
            calls in examples/sample-run/approved_adjustments.csv
"""
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from covenant_monitor import calc
from covenant_monitor.calc import (adjusted_ebitda, bridge_markdown, covenant_figures,
                                   fiscal_year_capex, headroom, status,
                                   test_covenants, write_results)
from covenant_monitor.data import (DATA_DIR, load_adjustments, load_cash_and_capex,
                                   load_debt_schedule, load_trial_balances, read_csv)
from covenant_monitor.review import load_approved
from covenant_monitor.terms import FY2025_CAPEX_LIMIT, capex_limit, limit_on, load_terms

REPO = Path(__file__).resolve().parent.parent
SAMPLE_APPROVED = REPO / "examples" / "sample-run" / "approved_adjustments.csv"
BALANCES, _ = load_trial_balances()
DEBT, CASH = load_debt_schedule(), load_cash_and_capex()
ADJUSTMENTS, CALLS, TERMS = load_adjustments(), load_approved(SAMPLE_APPROVED), load_terms()
AGREEMENT = (DATA_DIR / "credit_agreement_excerpt.md").read_text(encoding="utf-8")
TEST_DATES = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def iso(words):
    """'March 31, 2025' -> '2025-03-31'."""
    return datetime.strptime(words, "%B %d, %Y").strftime("%Y-%m-%d")


def clause(label):
    """The text of one lettered paragraph of Section 7.11, e.g. clause('(b)')."""
    start = AGREEMENT.index(f"**{label}")
    end = AGREEMENT.find("\n**(", start + 1)
    section_end = AGREEMENT.find("\n## ", start)
    stops = [x for x in (end, section_end) if x != -1]
    return AGREEMENT[start:min(stops) if stops else None]


def amount(text):
    """'$25,000,000' -> 25000000.0"""
    return float(text.replace("$", "").replace(",", ""))


def results_for(test_date):
    figures = covenant_figures(BALANCES, DEBT, CASH, test_date, ADJUSTMENTS, CALLS)
    capex = fiscal_year_capex(CASH, test_date) if test_date == "2026-09-30" else None
    return figures, test_covenants(figures, TERMS, test_date, capex)


class TestTermsMatchTheAgreement(unittest.TestCase):
    """Test 2: covenant_terms.csv agrees with credit_agreement_excerpt.md."""

    def test_2a_leverage_step_downs_match_the_table(self):
        through = re.findall(r"\| (\w+ \d+, \d{4}) through (\w+ \d+, \d{4}) \| ([\d.]+) to 1\.00 \|", AGREEMENT)
        after = re.findall(r"\| (\w+ \d+, \d{4}) and after \| ([\d.]+) to 1\.00 \|", AGREEMENT)
        table = [(iso(a), iso(b), float(x)) for a, b, x in through] + [(iso(a), None, float(x)) for a, x in after]
        csv_rows = [(r["effective_from"], r["effective_to"], r["threshold"])
                    for r in TERMS if r["covenant_id"] == "LEV"]
        self.assertEqual(len(table), 3)
        self.assertEqual(sorted(csv_rows), sorted(table))

    def test_2b_minimum_ratios_match(self):
        icr = re.search(r"not less than \*\*([\d.]+) to 1\.00\*\*", clause("(b)"))
        fccr = re.search(r"not less than \*\*([\d.]+) to 1\.00\*\*", clause("(c)"))
        self.assertEqual(limit_on(TERMS, "ICR", "2026-09-30"), float(icr.group(1)))
        self.assertEqual(limit_on(TERMS, "FCCR", "2026-09-30"), float(fccr.group(1)))

    def test_2c_liquidity_and_capex_limits_match(self):
        liq = re.search(r"not less than \*\*(\$[\d,]+)\*\*", clause("(d)"))
        capex = re.search(r"not to exceed \*\*(\$[\d,]+)\*\*", clause("(e)"))
        fy25 = re.search(r"fiscal 2025 limit: (\$[\d,]+)", clause("(e)"))
        self.assertEqual(limit_on(TERMS, "LIQ", "2026-09-30"), amount(liq.group(1)))
        self.assertEqual(limit_on(TERMS, "CAPEX", "2026-12-31"), amount(capex.group(1)))
        self.assertEqual(FY2025_CAPEX_LIMIT, amount(fy25.group(1)))
        self.assertIn("plus 50%", clause("(e)"))

    def test_2d_caps_in_the_code_match_the_definitions(self):
        g = re.search(r"- \(g\).*?not to exceed \*\*(\$[\d,]+)\*\*", AGREEMENT, re.S)
        h = re.search(r"- \(h\).*?shall not exceed \*\*(\d+)%\*\*", AGREEMENT, re.S)
        cash_cap = re.search(r"Unrestricted Cash in an amount not to exceed \*\*(\$[\d,]+)\*\*", AGREEMENT)
        self.assertEqual(calc.TRANSACTION_COST_CAP, amount(g.group(1)))
        self.assertEqual(calc.CLAUSE_H_CAP_PCT, int(h.group(1)) / 100)
        self.assertEqual(calc.UNRESTRICTED_CASH_CAP, amount(cash_cap.group(1)))

    def test_2e_only_leverage_and_fixed_charge_coverage_are_curable(self):
        """Section 7.12: the equity cure is for Section 7.11(a) or (c)."""
        self.assertIn("fails (or would fail) Section 7.11(a) or (c)", AGREEMENT)
        curable = {r["covenant_id"] for r in TERMS if r["curable"] == "yes"}
        self.assertEqual(curable, {"LEV", "FCCR"})

    def test_limit_in_force_follows_the_step_downs(self):
        self.assertEqual(limit_on(TERMS, "LEV", "2026-09-30"), 3.50)
        self.assertEqual(limit_on(TERMS, "LEV", "2027-03-31"), 3.50)
        self.assertEqual(limit_on(TERMS, "LEV", "2027-06-30"), 3.25)
        self.assertEqual(limit_on(TERMS, "LEV", "2028-03-31"), 3.25)
        self.assertEqual(limit_on(TERMS, "LEV", "2028-06-30"), 3.00)
        self.assertEqual(limit_on(TERMS, "LEV", "2030-12-31"), 3.00)

    def test_capex_limit_carries_forward_half_the_unused_amount(self):
        """FY2025 spent 16.0M of 20.0M; FY2026 = 22.0M + 50% x 4.0M = 24.0M."""
        fy25_spent = sum(r["capex_total"] for p, r in CASH.items() if p.startswith("2025"))
        self.assertEqual(fy25_spent, 16_000_000.0)
        self.assertEqual(capex_limit(TERMS, 2026, fy25_spent), 24_000_000.0)
        self.assertEqual(capex_limit(TERMS, 2026, 25_000_000.0), 22_000_000.0)  # nothing unused


class TestCovenantMath(unittest.TestCase):
    """Test 6: the covenant results match the answer key."""

    def test_6a_sep_30_2026_adjusted_ebitda_and_net_debt(self):
        figures, _ = results_for("2026-09-30")
        self.assertEqual(figures["adjusted_ebitda"], 59_712_950.00)
        self.assertEqual(figures["net_debt"], 180_175_000.00)
        key = {r["covenant_id"]: float(r["actual"]) for r in read_csv(DATA_DIR / "answer_key_covenants.csv")
               if r["covenant_id"] in ("EBITDA", "NET_DEBT")}
        self.assertEqual(figures["adjusted_ebitda"], key["EBITDA"])
        self.assertEqual(figures["net_debt"], key["NET_DEBT"])

    def test_6b_every_covenant_result_matches_the_answer_key(self):
        key = [r for r in read_csv(DATA_DIR / "answer_key_covenants.csv")
               if r["covenant_id"] not in ("EBITDA", "NET_DEBT")]
        ours = []
        for d in TEST_DATES:
            ours += results_for(d)[1]
        self.assertEqual(len(ours), len(key))  # 16 quarterly + 1 capex
        for k in key:
            mine = [r for r in ours if r["covenant_id"] == k["covenant_id"]
                    and (r["test_date"] == k["period_end"] or k["covenant_id"] == "CAPEX")][0]
            with self.subTest(period=k["period_end"], covenant=k["covenant_id"]):
                places = 2 if k["covenant_id"] in ("LIQ", "CAPEX") else 4
                self.assertAlmostEqual(mine["actual"], float(k["actual"]), places=places)
                self.assertEqual(mine["limit"], float(k["threshold"]))
                self.assertEqual(mine["comparator"], k["comparator"])
                self.assertEqual(mine["status"], k["status"])
                self.assertEqual(f"{mine['headroom_pct']:.1f}", k["headroom_pct"])

    def test_capped_bucket_is_trimmed_to_10_percent(self):
        e = adjusted_ebitda(BALANCES, "2026-09-30", ADJUSTMENTS, CALLS)
        self.assertEqual(e["buckets"]["capped"], 6_000_000.00)
        self.assertEqual(e["before_h"], 54_284_500.00)
        self.assertEqual(e["h_allowed"], 5_428_450.00)

    def test_both_rejections_count_nothing(self):
        e = adjusted_ebitda(BALANCES, "2026-09-30", ADJUSTMENTS, CALLS)
        rejected = {i["adjustment_id"]: i["counted"] for i in e["items"] if i["call"] == "reject"}
        self.assertEqual(rejected, {"ADJ-04": 0.0, "ADJ-10": 0.0})

    def test_pro_forma_counts_only_in_its_own_test_period(self):
        """Northbeam closed Jul 1, 2026, so Jun 30 has no pro forma add-back."""
        june = adjusted_ebitda(BALANCES, "2026-06-30", ADJUSTMENTS, CALLS)
        self.assertEqual(june["buckets"]["pro_forma"], 0.0)

    def test_add_backs_outside_the_test_period_are_left_out(self):
        """Dec 31, 2025 holds only the severance (ADJ-01)."""
        dec = adjusted_ebitda(BALANCES, "2025-12-31", ADJUSTMENTS, CALLS)
        self.assertEqual([i["adjustment_id"] for i in dec["items"] if i["counted"]], ["ADJ-01"])

    def test_net_debt_uses_principal_not_account_2600(self):
        """182,875,000 term loan + 18,000,000 revolver + 1,800,000 leases
        - 22,500,000 unrestricted cash = 180,175,000. Account 2600 (net of
        fees) and the 4,000,000 of restricted cash play no part."""
        figures, _ = results_for("2026-09-30")
        self.assertEqual(figures["gross_debt"], 182_875_000 + 18_000_000 + 1_800_000)
        self.assertEqual(figures["cash_netted"], 22_500_000)
        self.assertNotEqual(figures["gross_debt"], -BALANCES["2026-09-30"]["2600"])

    def test_cash_interest_leaves_out_fee_amortization(self):
        figures, _ = results_for("2026-09-30")
        self.assertEqual(figures["cash_interest"], 3749203.12 + 3692687.50 + 3807421.88 + 3853656.25)

    def test_liquidity_is_cash_plus_undrawn_revolver(self):
        """22.5M cash + (75.0M - 18.0M drawn - 3.5M letters of credit) = 76.0M."""
        figures, _ = results_for("2026-09-30")
        self.assertEqual(figures["liquidity"], 76_000_000.00)

    def test_cushion_takes_leverage_exactly_to_the_limit(self):
        figures, rows = results_for("2026-09-30")
        lev = [r for r in rows if r["covenant_id"] == "LEV"][0]
        at_limit = figures["net_debt"] / (figures["adjusted_ebitda"] - lev["cushion"])
        self.assertAlmostEqual(at_limit, 3.50, places=6)
        self.assertAlmostEqual(lev["cushion"], 8_234_378.57, places=2)

    def test_status_bands(self):
        self.assertEqual(status(headroom(3.10, 3.50, "max")), "pass")    # 11.4%
        self.assertEqual(status(headroom(3.20, 3.50, "max")), "tight")   # 8.6%
        self.assertEqual(status(headroom(3.60, 3.25, "max")), "breach")
        self.assertEqual(status(headroom(1.30, 1.25, "min")), "tight")   # 4.0%


class TestHandCheckedCaps(unittest.TestCase):
    """The two caps on made-up numbers you can follow on paper.

        reported EBITDA                       40.0
        (g) acquisition costs  3.0, cap 2.5   +2.5
        subtotal before clause (h)            42.5
        (h) bucket 6.0, cap 10% x 42.5 = 4.25 +4.25
        Adjusted EBITDA                       46.75   (all $M)
    """

    def test_caps_on_paper(self):
        balances = {}
        # A Test Period needs four quarters; only the income statement matters here.
        for q in ("2026-03-31", "2026-06-30", "2026-09-30", "2026-12-31"):
            ytd = {"2026-03-31": 1, "2026-06-30": 2, "2026-09-30": 3, "2026-12-31": 4}[q]
            balances[q] = {"4000": -10_000_000.0 * ytd, "7000": 0.0, "8000": 0.0, "6700": 0.0, "6100": 0.0}
        adjustments = [
            {"adjustment_id": "A", "period_end": "2026-06-30", "description": "deal fees", "ledger_account": "6500", "amount": 3_000_000.0},
            {"adjustment_id": "B", "period_end": "2026-12-31", "description": "synergies", "ledger_account": "n/a", "amount": 6_000_000.0},
        ]
        calls = {"A": {"right_call": "allow", "bucket": "transaction", "reason": "(g)"},
                 "B": {"right_call": "allow", "bucket": "capped", "reason": "(h)"}}
        e = adjusted_ebitda(balances, "2026-12-31", adjustments, calls)
        self.assertEqual(e["reported"], 40_000_000.0)
        self.assertEqual(e["transaction_allowed"], 2_500_000.0)
        self.assertEqual(e["before_h"], 42_500_000.0)
        self.assertEqual(e["h_allowed"], 4_250_000.0)
        self.assertEqual(e["adjusted"], 46_750_000.0)


class TestOutputFiles(unittest.TestCase):

    def test_cli_writes_results_and_bridge(self):
        with tempfile.TemporaryDirectory() as d:
            result = subprocess.run([sys.executable, "-m", "covenant_monitor", "2026-09-30", "--out", d,
                                     "--approved", str(SAMPLE_APPROVED)],
                                    cwd=REPO, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            out = Path(d) / "2026-09-30"
            rows = read_csv(out / "covenant_results.csv")
            self.assertEqual([r["covenant_id"] for r in rows], ["LEV", "ICR", "FCCR", "LIQ", "CAPEX"])
            self.assertEqual(rows[0]["actual"], "3.0174")
            self.assertEqual(rows[0]["status"], "pass")
            self.assertEqual(rows[4]["status"], "tight")
            bridge = (out / "ebitda_bridge.md").read_text(encoding="utf-8")
            self.assertIn("**Consolidated Adjusted EBITDA** | **59,712,950.00**", bridge)
            self.assertIn("The 10% cap trims the clause (h) bucket by 571,550.00.", bridge)
            for i in range(1, 11):
                self.assertIn(f"ADJ-{i:02d}", bridge)

    def test_formula_text_is_neutralised_in_csv(self):
        figures, rows = results_for("2026-09-30")
        rows[0]["note"] = "=HYPERLINK(\"http://example.invalid\")"
        with tempfile.TemporaryDirectory() as d:
            write_results(rows, Path(d) / "r.csv")
            text = (Path(d) / "r.csv").read_text(encoding="utf-8")
            self.assertIn("'=HYPERLINK", text)

    def test_pipes_in_descriptions_do_not_break_the_bridge(self):
        figures, _ = results_for("2026-09-30")
        figures["ebitda"]["items"][0] = {**figures["ebitda"]["items"][0], "description": "a | b"}
        self.assertIn("a / b", bridge_markdown(figures))


if __name__ == "__main__":
    unittest.main()
