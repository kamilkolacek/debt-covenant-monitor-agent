"""Stage 3 tests: Claude Code's add-back calls, the approve step and the review queue.

Run with:  python3 -m unittest discover tests -v

    Test 5  the add-back calls match the answer key 10 of 10, including both
            rejections, and the capped bucket is trimmed to $5,428,450

The tests never call Claude. They use the one reviewed set saved in
examples/sample-run/ (claude_calls.csv, and approved_adjustments.csv made
from it by the approve step).
"""
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from covenant_monitor import calc
from covenant_monitor.calc import (adjusted_ebitda, covenant_figures, fiscal_year_capex,
                                   load_answer_key_calls, test_covenants)
from covenant_monitor.data import (DATA_DIR, load_adjustments, load_cash_and_capex,
                                   load_debt_schedule, load_trial_balances, read_csv)
from covenant_monitor.review import (CLAUDE_COLUMNS, CLAUSE_TO_BUCKET, approval_log_path, approve,
                                     build_review_queue, check_calls, load_approved)
from covenant_monitor.terms import check_against_agreement, load_terms

REPO = Path(__file__).resolve().parent.parent
SAMPLE = REPO / "examples" / "sample-run"
CLAUDE_CALLS = read_csv(SAMPLE / "claude_calls.csv")
APPROVED = load_approved(SAMPLE / "approved_adjustments.csv")
PROPOSED = load_adjustments()
BALANCES, _ = load_trial_balances()
DEBT, CASH, TERMS = load_debt_schedule(), load_cash_and_capex(), load_terms()
CAPS = {"transaction": calc.TRANSACTION_COST_CAP, "clause_h_pct": calc.CLAUSE_H_CAP_PCT,
        "cash": calc.UNRESTRICTED_CASH_CAP}


def write_calls(rows, path):
    import csv
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CLAUDE_COLUMNS)
        w.writeheader()
        w.writerows(rows)


class TestClaudeCallsMatchTheAnswerKey(unittest.TestCase):
    """Test 5."""

    def test_5a_ten_of_ten_calls_match(self):
        key = load_answer_key_calls()
        self.assertEqual(len(CLAUDE_CALLS), 10)
        for c in CLAUDE_CALLS:
            with self.subTest(adjustment=c["adjustment_id"]):
                k = key[c["adjustment_id"]]
                bucket = CLAUSE_TO_BUCKET[c["clause"]]
                self.assertEqual("allow" if bucket else "reject", k["right_call"])
                self.assertEqual(bucket or "none", k["bucket"])

    def test_5b_both_rejections(self):
        rejected = [c["adjustment_id"] for c in CLAUDE_CALLS if c["clause"] == "none"]
        self.assertEqual(rejected, ["ADJ-04", "ADJ-10"])

    def test_5c_capped_bucket_trimmed_with_approved_calls(self):
        e = adjusted_ebitda(BALANCES, "2026-09-30", PROPOSED, APPROVED)
        self.assertEqual(e["h_allowed"], 5_428_450.00)
        self.assertEqual(e["adjusted"], 59_712_950.00)

    def test_every_reason_quotes_the_agreement(self):
        """Each reason quotes words that really are in the agreement."""
        import re
        text = (DATA_DIR / "credit_agreement_excerpt.md").read_text(encoding="utf-8").replace("**", "")
        agreement = re.sub(r"\s+", " ", text)  # the agreement wraps lines; quotes don't
        for c in CLAUDE_CALLS:
            quotes = re.findall(r'"([^"]+)"', c["reason"])
            with self.subTest(adjustment=c["adjustment_id"]):
                self.assertTrue(quotes, c["reason"])
                for q in quotes:
                    for piece in q.split(" ... "):  # "..." marks words left out
                        self.assertTrue(piece in agreement, f"not in the agreement: {piece}")

    def test_sample_calls_pass_every_rule(self):
        self.assertEqual(check_calls(CLAUDE_CALLS, PROPOSED), [])


class TestCallRules(unittest.TestCase):
    """Claude may never change an amount, add an item or drop one."""

    def test_changed_amount_is_refused(self):
        rows = [dict(c) for c in CLAUDE_CALLS]
        rows[6]["amount"] = "6000000.00"
        self.assertTrue(any("may not be changed" in p for p in check_calls(rows, PROPOSED)))

    def test_added_item_is_refused(self):
        rows = [dict(c) for c in CLAUDE_CALLS] + [{**CLAUDE_CALLS[0], "adjustment_id": "ADJ-99"}]
        self.assertTrue(any("may not be added" in p for p in check_calls(rows, PROPOSED)))

    def test_dropped_item_is_refused(self):
        rows = [dict(c) for c in CLAUDE_CALLS][1:]
        self.assertTrue(any("may not be dropped" in p for p in check_calls(rows, PROPOSED)))

    def test_unknown_clause_and_rating_are_refused(self):
        rows = [dict(c) for c in CLAUDE_CALLS]
        rows[0]["clause"], rows[0]["rating"] = "z", "sure"
        problems = check_calls(rows, PROPOSED)
        self.assertEqual(len(problems), 2)


class TestApproveStep(unittest.TestCase):

    def test_approve_records_reviewer_date_and_note(self):
        with tempfile.TemporaryDirectory() as d:
            approved = Path(d) / "approved_adjustments.csv"
            n = approve(SAMPLE / "claude_calls.csv", PROPOSED, "Pat Reviewer", "first pass", approved,
                        now=datetime(2026, 11, 10, 9, 30))
            self.assertEqual(n, 10)
            rows = read_csv(approved)
            self.assertEqual({r["approved_by"] for r in rows}, {"Pat Reviewer"})
            self.assertEqual(rows[0]["approved_at"], "2026-11-10 09:30:00")
            self.assertEqual(rows[0]["note"], "first pass")
            log = read_csv(approval_log_path(approved))
            self.assertEqual([r["action"] for r in log], ["new"] * 10)

    def test_a_reviewers_change_is_logged_and_used(self):
        """The reviewer rejects the synergies (ADJ-07). The log says 'changed',
        and the math drops it: the clause (h) bucket falls to 3.0M, under the cap."""
        with tempfile.TemporaryDirectory() as d:
            approved = Path(d) / "approved_adjustments.csv"
            approve(SAMPLE / "claude_calls.csv", PROPOSED, "Pat", "", approved)
            rows = [dict(c) for c in CLAUDE_CALLS]
            rows[6]["clause"] = "none"
            edited = Path(d) / "edited.csv"
            write_calls(rows, edited)
            approve(edited, PROPOSED, "Pat", "synergies not supported", approved)
            log = read_csv(approval_log_path(approved))
            self.assertEqual(len(log), 20)  # added to, never rewritten
            self.assertEqual([r["action"] for r in log if r["adjustment_id"] == "ADJ-07"], ["new", "changed"])
            e = adjusted_ebitda(BALANCES, "2026-09-30", PROPOSED, load_approved(approved))
            self.assertEqual(e["buckets"]["capped"], 3_000_000.00)
            self.assertEqual(e["h_allowed"], 3_000_000.00)
            self.assertEqual(e["adjusted"], 57_284_500.00)

    def test_blank_reviewer_is_refused(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            approve(SAMPLE / "claude_calls.csv", PROPOSED, "  ", "", Path(d) / "a.csv")

    def test_bad_calls_file_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            rows = [dict(c) for c in CLAUDE_CALLS]
            rows[0]["amount"] = "1.00"
            bad = Path(d) / "bad.csv"
            write_calls(rows, bad)
            with self.assertRaises(ValueError):
                approve(bad, PROPOSED, "Pat", "", Path(d) / "a.csv")
            self.assertFalse((Path(d) / "a.csv").exists())

    def test_unapproved_items_count_for_nothing(self):
        partial = {k: v for k, v in APPROVED.items() if k != "ADJ-02"}
        e = adjusted_ebitda(BALANCES, "2026-09-30", PROPOSED, partial)
        item = [i for i in e["items"] if i["adjustment_id"] == "ADJ-02"][0]
        self.assertEqual(item["counted"], 0.0)
        self.assertEqual(e["buckets"]["non_cash"], 0.0)

    def test_rows_without_a_reviewer_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "approved.csv"
            path.write_text((SAMPLE / "approved_adjustments.csv").read_text(encoding="utf-8")
                            .replace("Demo Reviewer", ""), encoding="utf-8")
            self.assertEqual(load_approved(path), {})


class TestReviewQueue(unittest.TestCase):

    def queue(self, calls=APPROVED):
        figures = covenant_figures(BALANCES, DEBT, CASH, "2026-09-30", PROPOSED, calls)
        results = test_covenants(figures, TERMS, "2026-09-30", fiscal_year_capex(CASH, "2026-09-30"))
        return build_review_queue(figures, results, calls)

    def test_flags_for_sep_30_2026(self):
        flags = [(q["flag"], q["item"]) for q in self.queue()]
        self.assertEqual(flags, [
            ("ADDBACK_JUDGMENT", "ADJ-10"),   # rejected, 88.0M
            ("ADDBACK_JUDGMENT", "ADJ-07"),   # medium: synergies, 3.0M
            ("PRO_FORMA", "ADJ-09"),          # 2.1M
            ("ADDBACK_JUDGMENT", "ADJ-04"),   # rejected, 1.5M
            ("ADDBACK_JUDGMENT", "ADJ-05"),   # medium: Kestrel closed after the test date, 0.9M
            ("CAP_APPLIED", "clause (h)"),    # trimmed 571,550
            ("TIGHT", "CAPEX"),               # 400,000 of room
        ])

    def test_largest_dollar_effect_first(self):
        amounts = [q["dollar_effect"] for q in self.queue()]
        self.assertEqual(amounts, sorted(amounts, reverse=True))

    def test_unapproved_item_is_queued(self):
        partial = {k: v for k, v in APPROVED.items() if k != "ADJ-02"}
        items = [q for q in self.queue(partial) if q["item"] == "ADJ-02"]
        self.assertEqual(items[0]["flag"], "ADDBACK_JUDGMENT")
        self.assertIn("No approved call", items[0]["detail"])


class TestTermsCheck(unittest.TestCase):
    """TERMS_MISMATCH: a wrong terms file stops the run."""

    def test_terms_match_today(self):
        agreement = (DATA_DIR / "credit_agreement_excerpt.md").read_text(encoding="utf-8")
        self.assertEqual(check_against_agreement(TERMS, agreement, CAPS), [])

    def test_a_mistyped_step_down_is_caught(self):
        agreement = (DATA_DIR / "credit_agreement_excerpt.md").read_text(encoding="utf-8")
        wrong = [dict(r) for r in TERMS]
        wrong[1]["effective_from"] = "2027-09-30"  # the 3.25x step-down, a quarter late
        problems = check_against_agreement(wrong, agreement, CAPS)
        self.assertEqual(len(problems), 1)
        self.assertIn("Leverage limits and step-down dates", problems[0])

    def test_a_wrong_cap_is_caught(self):
        agreement = (DATA_DIR / "credit_agreement_excerpt.md").read_text(encoding="utf-8")
        problems = check_against_agreement(TERMS, agreement, {**CAPS, "cash": 30_000_000.0})
        self.assertEqual(len(problems), 1)


class TestCommandLine(unittest.TestCase):

    def run_cli(self, *args, cwd=REPO):
        return subprocess.run([sys.executable, "-m", "covenant_monitor", *args],
                              cwd=cwd, capture_output=True, text=True)

    def test_approve_then_run(self):
        with tempfile.TemporaryDirectory() as d:
            approved = Path(d) / "approved_adjustments.csv"
            r = self.run_cli("approve", str(SAMPLE / "claude_calls.csv"), "--by", "Pat", "--approved", str(approved))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = self.run_cli("2026-09-30", "--approved", str(approved), "--out", d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("Review queue: 14 item(s)", r.stdout)  # 7 from stage 3, 7 from the forecast
            queue = read_csv(Path(d) / "2026-09-30" / "review_queue.csv")
            addbacks = [q["item"] for q in queue if q["flag"] == "ADDBACK_JUDGMENT"]
            self.assertEqual(addbacks, ["ADJ-10", "ADJ-07", "ADJ-04", "ADJ-05"])

    def test_no_approved_calls_says_what_to_do(self):
        with tempfile.TemporaryDirectory() as d:
            r = self.run_cli("2026-09-30", "--approved", str(Path(d) / "none.csv"), "--out", d)
            self.assertEqual(r.returncode, 1)
            self.assertIn("/addback-review", r.stdout)


if __name__ == "__main__":
    unittest.main()
