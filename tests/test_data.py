"""Stage 1 tests: the sample data loads, balances and ties out.

Run with:  python3 -m unittest discover tests -v

The scope numbers its tests 1 to 8. Stage 1 covers:
    Test 1  each trial balance balances, and quarters add back to year to date
    Test 3  debt and cash tie out to the ledger
    Test 4  a hand-checked one-quarter example you can follow on paper

The last class lists known problems in the sample data as expected failures.
They don't change any covenant figure. If someone fixes the data, Python
reports an "unexpected success": that is the cue to delete the test's
expectedFailure line.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from covenant_monitor.data import (DATA_DIR, load_adjustments, load_cash_and_capex,
                                   load_debt_schedule, load_trial_balances, net_income,
                                   quarter, quarter_ends, sum_flows, test_period,
                                   test_period_end_dates, total_balance)
from covenant_monitor import tieout

REPO = Path(__file__).resolve().parent.parent
BALANCES, NAMES = load_trial_balances()
DEBT = load_debt_schedule()
CASH = load_cash_and_capex()


def reported_ebitda(income_statement):
    """Net income + interest (7000) + tax (8000) + D&A (6700) + stock comp (6100).
    Used here only to check the scope's starting figure; stage 2 owns the real build."""
    a = income_statement
    return round(net_income(a) + a["7000"] + a["8000"] + a["6700"] + a["6100"], 2)


class TestLoading(unittest.TestCase):

    def test_seven_quarter_ends_in_every_file(self):
        expected = ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31",
                    "2026-03-31", "2026-06-30", "2026-09-30"]
        self.assertEqual(quarter_ends(BALANCES), expected)
        self.assertEqual(sorted(DEBT), expected)
        self.assertEqual(sorted(CASH), expected)

    def test_47_accounts_each_quarter(self):
        """The Lumina standard chart from coa-mapping-agent has 47 accounts."""
        for p, accounts in BALANCES.items():
            with self.subTest(period=p):
                self.assertEqual(len(accounts), 47)

    def test_account_name_with_a_comma_loads(self):
        self.assertEqual(NAMES["7100"], "Other income and expense, net")

    def test_ten_proposed_adjustments(self):
        adjustments = load_adjustments()
        self.assertEqual(len(adjustments), 10)
        self.assertEqual(adjustments[7]["amount"], -800000.0)

    def test_duplicate_account_is_refused(self):
        rows = ("entity_id,entity_name,period_end,currency,account_id,account_name,debit,credit\n"
                "LUM,Lumina,2026-03-31,USD,1000,Cash,5.00,0.00\n"
                "LUM,Lumina,2026-03-31,USD,1000,Cash,0.00,5.00\n")
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "tb.csv"
            path.write_text(rows, encoding="utf-8")
            with self.assertRaises(ValueError):
                load_trial_balances(path)


class TestTrialBalances(unittest.TestCase):
    """Test 1: each trial balance balances, and quarters add back to year to date."""

    def test_1a_each_trial_balance_balances(self):
        for p in quarter_ends(BALANCES):
            with self.subTest(period=p):
                self.assertEqual(total_balance(BALANCES[p]), 0.0)

    def test_1b_quarters_add_back_to_year_to_date(self):
        for c in tieout.check_quarters_add_to_ytd(BALANCES):
            with self.subTest(period=c["period"]):
                self.assertEqual(c["status"], "pass", c)

    def test_march_quarter_is_the_year_to_date_balance(self):
        """Income statement accounts start again each January."""
        self.assertEqual(quarter(BALANCES, "2026-03-31")["4000"], BALANCES["2026-03-31"]["4000"])

    def test_balance_sheet_accounts_are_not_differenced(self):
        self.assertEqual(quarter(BALANCES, "2026-09-30")["1000"], 26500000.0)

    def test_test_period_equals_full_year_plus_ytd_minus_prior_ytd(self):
        """The usual LTM shortcut: FY2025 + 9 months 2026 - 9 months 2025."""
        ltm = test_period(BALANCES, "2026-09-30")
        for account, amount in ltm.items():
            shortcut = (BALANCES["2025-12-31"][account] + BALANCES["2026-09-30"][account]
                        - BALANCES["2025-09-30"][account])
            with self.subTest(account=account):
                self.assertAlmostEqual(amount, shortcut, places=2)

    def test_test_period_needs_four_quarters(self):
        self.assertEqual(test_period_end_dates(BALANCES, "2025-12-31"),
                         ["2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31"])
        with self.assertRaises(ValueError):
            test_period(BALANCES, "2025-09-30")

    def test_test_period_leaves_out_the_balance_sheet(self):
        self.assertNotIn("1000", test_period(BALANCES, "2026-09-30"))


class TestDebtAndCashTieOut(unittest.TestCase):
    """Test 3: the ledger agrees with the debt schedule and the cash detail."""

    def test_3a_account_2600_is_principal_minus_unamortized_fees(self):
        for p in quarter_ends(BALANCES):
            d = DEBT[p]
            with self.subTest(period=p):
                self.assertAlmostEqual(
                    -BALANCES[p]["2600"],
                    d["term_loan_principal"] + d["revolver_drawn"] - d["unamortized_financing_fees"],
                    places=2)

    def test_3b_account_1000_is_unrestricted_plus_restricted_cash(self):
        for p in quarter_ends(BALANCES):
            with self.subTest(period=p):
                self.assertAlmostEqual(
                    BALANCES[p]["1000"],
                    CASH[p]["unrestricted_cash"] + CASH[p]["restricted_cash"], places=2)

    def test_3c_interest_expense_is_cash_interest_plus_fee_amortization(self):
        for p in quarter_ends(BALANCES):
            with self.subTest(period=p):
                self.assertAlmostEqual(
                    quarter(BALANCES, p)["7000"],
                    DEBT[p]["cash_interest_paid"] + DEBT[p]["financing_fee_amortization"], places=2)

    def test_restricted_cash_is_4m_every_quarter(self):
        for p in quarter_ends(BALANCES):
            self.assertEqual(CASH[p]["restricted_cash"], 4000000.0)

    def test_every_required_check_passes(self):
        required = [c for c in tieout.run_all(BALANCES, DEBT, CASH) if c["required"]]
        self.assertEqual(len(required), 35)  # 7 balance + 7 YTD + 21 debt, cash and interest
        self.assertEqual([c for c in required if c["status"] == "fail"], [])


class TestHandCheckedExample(unittest.TestCase):
    """Test 4: one quarter you can follow on paper.

    Part A, made-up numbers, shows how year-to-date becomes a quarter:

        account          YTD Sep 30   YTD Dec 31   quarter to Dec 31
        4000 Revenue       -900.00     -1,250.00     -350.00  (= -1,250 - -900)
        6000 Salaries       600.00        800.00      200.00  (=    800 -  600)
        1000 Cash         1,000.00      1,450.00    1,450.00  (balance sheet: the balance)
        3100 Equity        -700.00       -700.00     -700.00
                                                    -------
        net income for the quarter = -(-350 + 200)  =  150.00

    Part B, Lumina's real quarter to Sep 30, 2026 (YTD Sep minus YTD Jun):

        7000 Interest expense    11,653,765.63 - 7,700,109.38 = 3,953,656.25
             which is cash interest 3,853,656.25 + fee amortization 100,000.00
        8000 Income tax           2,718,656.25 - 1,518,573.75 = 1,200,082.50
        6700 D&A                  7,500,000.00 - 4,940,000.00 = 2,560,000.00
        6100 Stock comp           6,150,000.00 - 4,050,000.00 = 2,100,000.00
        7100 Other income         -1,900,000.00 - -950,000.00 =  -950,000.00
             a credit: 150,000.00 recurring + the 800,000.00 gain on sale (ADJ-08)
        Net income for the quarter                            = 3,800,261.25
        Reported EBITDA = 3,800,261.25 + 3,953,656.25 + 1,200,082.50
                          + 2,560,000.00 + 2,100,000.00        = 13,614,000.00

    And the four quarters to Sep 30, 2026 give reported EBITDA of 48,984,500.00,
    the $48.98M the scope starts from.
    """

    def test_4a_made_up_quarter(self):
        balances = {
            "2026-09-30": {"1000": 1000.00, "3100": -700.00, "4000": -900.00, "6000": 600.00},
            "2026-12-31": {"1000": 1450.00, "3100": -700.00, "4000": -1250.00, "6000": 800.00},
        }
        q = quarter(balances, "2026-12-31")
        self.assertEqual(q, {"1000": 1450.00, "3100": -700.00, "4000": -350.00, "6000": 200.00})
        self.assertEqual(net_income(q), 150.00)

    def test_4b_lumina_quarter_to_sep_30_2026(self):
        q = quarter(BALANCES, "2026-09-30")
        self.assertEqual(q["7000"], 3953656.25)
        self.assertEqual(q["7000"], DEBT["2026-09-30"]["cash_interest_paid"] + 100000.00)
        self.assertEqual(q["8000"], 1200082.50)
        self.assertEqual(q["6700"], 2560000.00)
        self.assertEqual(q["6100"], 2100000.00)
        self.assertEqual(q["7100"], -950000.00)
        self.assertEqual(net_income(q), 3800261.25)
        self.assertEqual(reported_ebitda(q), 13614000.00)

    def test_4c_test_period_reported_ebitda_matches_scope(self):
        self.assertEqual(reported_ebitda(test_period(BALANCES, "2026-09-30")), 48984500.00)

    def test_4d_test_period_flows_from_the_schedules(self):
        """Cash interest and scheduled principal for the four quarters to Sep 30, 2026."""
        periods = test_period_end_dates(BALANCES, "2026-09-30")
        flows = sum_flows(DEBT, ["cash_interest_paid", "scheduled_principal_paid"], periods)
        self.assertEqual(flows["cash_interest_paid"],
                         3749203.12 + 3692687.50 + 3807421.88 + 3853656.25)
        self.assertEqual(flows["scheduled_principal_paid"], 4 * 1187500.00)


class TestCommandLine(unittest.TestCase):

    def test_cli_runs_and_writes_the_tieout(self):
        with tempfile.TemporaryDirectory() as d:
            result = subprocess.run(
                [sys.executable, "-m", "covenant_monitor", "2026-09-30", "--out", d,
                 "--approved", str(REPO / "examples" / "sample-run" / "approved_adjustments.csv")],
                cwd=REPO, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("35 of 35 required checks pass", result.stdout)
            report = (Path(d) / "2026-09-30" / "tieout.md").read_text(encoding="utf-8")
            self.assertIn("Required checks: 35 of 35 pass.", report)

    def test_cli_refuses_a_date_not_in_the_data(self):
        with tempfile.TemporaryDirectory() as d:
            result = subprocess.run(
                [sys.executable, "-m", "covenant_monitor", "2026-08-31", "--out", d],
                cwd=REPO, capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("not a quarter-end", result.stdout)


def _notes(name_starts_with):
    return [c for c in tieout.run_all(BALANCES, DEBT, CASH)
            if not c["required"] and c["check"].startswith(name_starts_with)]


class TestKnownDataIssues(unittest.TestCase):
    """Problems found in the sample data while building stage 1.

    Each expectedFailure test says what SHOULD be true and fails today. None of
    them changes a covenant figure. The account 7100 sign error found at the same
    time was fixed in tools/make_sample_data.py on Dec 26, 2026; its two tests
    below now pass and guard against it coming back.
    """

    @unittest.expectedFailure
    def test_unamortized_fees_fall_by_fee_amortization(self):
        """Fees fall 50K a quarter, but the schedule (and account 7000) amortizes 100K."""
        self.assertTrue(all(c["status"] == "pass" for c in _notes("Unamortized fees")))

    @unittest.expectedFailure
    def test_lease_financed_capex_adds_to_finance_leases(self):
        """600K (Q1 2026) and 900K (Q3 2026) of capex is 'financed by finance leases',
        yet the finance lease balance still falls 100K in those quarters."""
        self.assertTrue(all(c["status"] == "pass" for c in _notes("Finance leases")))

    @unittest.expectedFailure
    def test_account_2700_holds_the_finance_leases(self):
        """data/README.md says finance leases sit in 2700, but 2700 is the balancing
        figure and shows a DEBIT every quarter (-7.7M to -26.0M as a liability)."""
        self.assertTrue(all(c["status"] == "pass" for c in _notes("Account 2700")))

    def test_retained_earnings_roll_into_2026(self):
        """Fixed Dec 26, 2026: retained earnings rise by exactly FY2025 net income.
        (Before the fix, 7100 had the wrong sign and this was 1.2M off.)"""
        notes = _notes("Retained earnings")
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["status"], "pass", notes)

    def test_gain_on_sale_shows_as_a_credit_in_7100(self):
        """Fixed Dec 26, 2026: the 800K gain ADJ-08 deducts is a credit in 7100."""
        notes = _notes("ADJ-08")
        self.assertEqual(notes[0]["status"], "pass", notes)

    def test_every_add_back_is_backed_by_its_ledger_account(self):
        backed = tieout.check_adjustments_in_ledger(BALANCES, load_adjustments())
        self.assertEqual(len(backed), 8)
        self.assertTrue(all(c["status"] == "pass" for c in backed), backed)


if __name__ == "__main__":
    unittest.main()
