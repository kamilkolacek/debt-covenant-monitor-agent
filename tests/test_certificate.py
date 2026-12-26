"""Stage 5 tests: the compliance certificate draft, the tie-out and the saved sample run.

Run with:  python3 -m unittest discover tests -v

    Test 8  the certificate draft says DRAFT, leaves the signature blank, and
            every number in it equals covenant_results.csv
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from covenant_monitor.certificate import due_date, money
from covenant_monitor.data import read_csv

REPO = Path(__file__).resolve().parent.parent
SAMPLE = REPO / "examples" / "sample-run"
APPROVED_REL = "examples/sample-run/approved_adjustments.csv"
OUTPUT_FILES = ["covenant_results.csv", "ebitda_bridge.md", "forecast_risk.csv", "review_queue.csv",
                "compliance_certificate_draft.md", "tieout.md"]


def run(out):
    return subprocess.run([sys.executable, "-m", "covenant_monitor", "2026-09-30",
                           "--approved", APPROVED_REL, "--out", str(out)],
                          cwd=REPO, capture_output=True, text=True)


class TestCertificateDraft(unittest.TestCase):
    """Test 8."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.result = run(cls.tmp.name)
        out = Path(cls.tmp.name) / "2026-09-30"
        cls.cert = (out / "compliance_certificate_draft.md").read_text(encoding="utf-8")
        cls.results = read_csv(out / "covenant_results.csv")
        cls.tieout = (out / "tieout.md").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_run_succeeds(self):
        self.assertEqual(self.result.returncode, 0, self.result.stdout + self.result.stderr)

    def test_8a_marked_draft(self):
        self.assertTrue(self.cert.startswith("# DRAFT: NOT FOR DELIVERY"))

    def test_8b_signature_block_is_blank(self):
        sig = self.cert.split("## Signature", 1)[1]
        for field in ("Name", "Title", "Signature", "Date"):
            self.assertRegex(sig, rf"{field}: _+\n")
        self.assertNotIn("Demo Reviewer", sig)

    def test_8c_every_covenant_number_equals_covenant_results(self):
        for r in self.results:
            with self.subTest(covenant=r["covenant_id"]):
                if r["covenant_id"] in ("LIQ", "CAPEX"):
                    self.assertIn(money(float(r["actual"])), self.cert)
                    self.assertIn(money(float(r["limit"])), self.cert)
                else:
                    self.assertIn(f"{float(r['actual']):.2f} to 1.00", self.cert)
                    self.assertIn(f"{float(r['limit']):.2f} to 1.00", self.cert)

    def test_8d_no_default_statement_is_left_to_the_cfo(self):
        self.assertIn("[CFO TO CONFIRM:", self.cert)

    def test_reconciliation_adds_up(self):
        """Schedule 6: net income plus every line equals Adjusted EBITDA."""
        sched = self.cert.split("## Schedule 6", 1)[1].split("## Signature", 1)[0]
        amounts = []
        for line in sched.splitlines():
            m = re.search(r"\| \(?\$([\d,]+\.\d\d)\)? \|$", line)
            if m and "Consolidated Adjusted EBITDA" not in line:
                value = float(m.group(1).replace(",", ""))
                amounts.append(-value if "($" in line else value)
        total = re.search(r"\*\*Consolidated Adjusted EBITDA\*\* \| \| \*\*\$([\d,]+\.\d\d)\*\*", sched)
        self.assertAlmostEqual(sum(amounts), float(total.group(1).replace(",", "")), places=2)
        self.assertEqual(total.group(1), "59,712,950.00")

    def test_rejected_add_backs_are_named_not_counted(self):
        self.assertIn("Proposed add-backs not included: ADJ-04 (reject), ADJ-10 (reject).", self.cert)

    def test_due_date_follows_section_6_01_d(self):
        self.assertEqual(due_date("2026-09-30"), "2026-11-14")   # 45 days after a quarter
        self.assertEqual(due_date("2026-12-31"), "2027-03-31")   # 90 days after the year
        self.assertIn("**Due:** 2026-11-14", self.cert)

    def test_tieout_checks_all_pass(self):
        top = self.tieout.split("## Data checks")[0]
        self.assertEqual(top.count("| PASS |"), 6)
        self.assertNotIn("| FAIL |", top)


class TestSavedSampleRun(unittest.TestCase):
    """examples/sample-run/2026-09-30 is what the agent writes today."""

    def test_saved_outputs_match_a_fresh_run(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(d).returncode, 0)
            for name in OUTPUT_FILES:
                with self.subTest(file=name):
                    fresh = (Path(d) / "2026-09-30" / name).read_text(encoding="utf-8")
                    saved = (SAMPLE / "2026-09-30" / name).read_text(encoding="utf-8")
                    self.assertEqual(fresh, saved, f"Rerun the sample: python3 -m covenant_monitor 2026-09-30 "
                                                   f"--approved {APPROVED_REL} --out examples/sample-run")


if __name__ == "__main__":
    unittest.main()
