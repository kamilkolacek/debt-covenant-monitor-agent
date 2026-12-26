# CLAUDE.md

Notes for Claude Code when working in this repo.

## What this project is

debt-covenant-monitor-agent tests Lumina Streaming Co. (a made-up demo company) against the
financial covenants in its credit agreement each quarter, shows the headroom on each one,
projects the next four quarters from the forecast, and drafts the compliance certificate for
the CFO to review and sign. It never signs anything, sends anything to a lender, or writes to
a ledger.

Split of work:
- **Plain Python** does the covenant math and the tie-outs.
- **Claude Code** reads the agreement's definitions and judges management's EBITDA add-backs.
- **A person** approves every number before it leaves the building, and signs the certificate.

## The main rule: definitions come from the agreement, not GAAP

Every covenant figure follows the definitions in `data/credit_agreement_excerpt.md`, even where
GAAP or the ledger says something else. In the sample agreement that means:

- **Debt is principal**, from `data/debt_schedule.csv`. Account 2600 shows loans net of
  unamortized fees, so never use 2600 as covenant debt.
- **Only unrestricted cash nets against debt**, capped at $25M. Account 1000 includes $4M of
  restricted cash.
- **Operating leases are not debt** (frozen GAAP). Finance leases are.
- **Undrawn letters of credit are not debt**, but they do reduce revolver availability.
- **Cash interest excludes fee amortization**, which sits inside account 7000.
- **Content amortization stays in EBITDA.** Only clause (d) depreciation and intangible
  amortization is added back.
- **Never copy answers from `data/answer_key_*.csv`** into the code or into Claude's add-back
  calls. The answer keys are only for scoring (`calc.load_answer_key_calls()` exists for tests).

## Rules the stage 2 math follows

- Add-backs build in the agreement's order: reported EBITDA, then (e), (f), (g) capped at $2.5M,
  pro forma, then the clause (h) bucket capped at 10% of that subtotal.
- A pro forma add-back counts only for the Test Period ending on its own date.
- Letters of credit in the sample are undrawn: not debt, but they reduce revolver availability.
- Fiscal-year capex = quarters spent + the rest of the year from the base forecast (unfinanced capex
  only, so no new lease-financed capex is assumed). Limit = $22M + 50% of last year's unused.

## Year to date

Income statement accounts (4000 and up) in the trial balance are year to date and reset each
January. A quarter is this quarter-end minus the last one in the same year; a Test Period is the
sum of four quarters. Balance sheet accounts are a point in time and are never summed.
`covenant_monitor/data.py` does this; use its `quarter()` and `test_period()`.

## House style

- Standard-library Python only (no pip installs), tests with `unittest`.
- Keep the code short, with plain comments. The owner is a finance person, not a full-time
  Python developer.
- All data is synthetic. Never add real company data, real credit agreements, lender numbers,
  names of real people, keys or tokens.

## Folder layout

```
covenant_monitor/     the Python package
  data.py             load the CSVs, YTD -> quarters, Test Periods (stage 1)
  tieout.py           stage 1 checks: balances, YTD, debt and cash to the ledger, rollforward notes
  terms.py            covenant_terms.csv, the limit in force on a date, capex carry-forward (stage 2)
  calc.py             Adjusted EBITDA in the agreement's order, net debt, the covenant tests,
                      covenant_results.csv and ebitda_bridge.md (stage 2)
  review.py           checks Claude's add-back calls, the approve step, the review queue (stage 3)
  forecast.py         rolls the Test Period through the forecast, sizes cures and paydowns (stage 4)
  safe_csv.py         escapes text that could run as a spreadsheet formula in output CSVs
  __main__.py         command line: python3 -m covenant_monitor 2026-09-30, and approve
  certificate.py      the certificate draft and tieout.md (stage 5)
.claude/commands/
  addback-review.md   the /addback-review judgment step (stage 3)
examples/sample-run/
  claude_calls.csv          one reviewed set of Claude Code's calls, so tests never call Claude
  approved_adjustments.csv  those calls after the approve step (reviewer "Demo Reviewer")
  approval_log.csv          the matching log
  2026-09-30/               a full run on those calls (a test checks it matches a fresh run)
tests/                unittest tests, one file per stage
  test_data.py        stage 1 (scope tests 1, 3 and 4), plus known data issues as expected failures
  test_calc.py        stage 2 (scope tests 2 and 6)
  test_review.py      stage 3 (scope test 5), the approve step, the review queue, the terms check
  test_forecast.py    stage 4 (scope test 7)
  test_certificate.py stage 5 (scope test 8) and the saved sample run
data/                 synthetic sample data and answer keys (see data/README.md)
tools/                scripts that built the sample data and the answer keys
output/               files the agent writes (not committed)
data/approved_adjustments.csv, data/approval_log.csv   written by the approve step (not committed)
```

## Commands

```bash
python3 -m unittest discover tests -v      # run all tests
python3 -m covenant_monitor 2026-09-30     # terms check, tie-out, covenants, bridge, review queue
python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv
python3 -m covenant_monitor approve output/claude_calls.csv --by "Name" --note "why"   # after a person reviews
```

## The judgment step (/addback-review)

Claude Code names a clause for each proposed add-back (e, f, g, h, pro_forma or none), rates itself
high, medium or low, and quotes the clause in a one-line reason, writing `output/claude_calls.csv`.
It never changes an amount, adds an item or drops one; the approve step refuses a file that does.
Only a person runs the approve step. calc.py uses only approved calls, and an item with no approved
call counts for nothing and goes to the review queue. Medium and low calls, rejections, caps,
pro forma amounts and tight covenants all go to the review queue, largest dollar effect first.

## Forecast rules (stage 4)

- The forecast starts after the last actual quarter; Test Periods mix actual and forecast quarters.
- A forecast quarter's expected add-backs go in the capped clause (h) bucket; its pro forma amount
  counts only for its own Test Period.
- An equity cure adds to EBITDA for leverage and fixed charge coverage only, never reduces debt, and
  counts in the next three Test Periods too, so a later quarter shows only what is still missing.
  More than two cures in four quarters is flagged as not allowed.
- STEP_DOWN_SOON looks two quarter-ends ahead of the test date.

## The certificate (stage 5)

The draft starts "DRAFT: NOT FOR DELIVERY", leaves the no-default statement as a bracketed item for
the CFO, and leaves the signature block blank. Never fill in a signature, a name or a date there,
and never write anything that sends it.

After changing code that alters any output, rerun the sample so the saved files stay current:
`python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv --out examples/sample-run`

## Known data issues (stage 1 found them; see TestKnownDataIssues)

- Unamortized fees fall 50K a quarter while fee amortization is 100K a quarter.
- Lease-financed capex doesn't increase the finance lease balance.
- Account 2700 is the balancing figure and shows a debit balance, so finance leases can't be tied
  to the ledger. Use debt_schedule.csv for finance leases.

Fixed Dec 26, 2026: account 7100 (other income) had the wrong sign in the trial balance. The fix is
in tools/make_sample_data.py; the data and answer keys were rebuilt with both tools scripts.
