# debt-covenant-monitor-agent

![python](https://img.shields.io/badge/python-3.10%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![license](https://img.shields.io/badge/license-MIT-lightgrey)

**An open-source Claude Code agent that tests a borrower against the financial covenants in its credit agreement every quarter. It builds Adjusted EBITDA the way the agreement defines it, shows the headroom and dollar cushion on each covenant, projects the next four quarters from the forecast, sizes the equity cure for any breach, and drafts the compliance certificate for the CFO to review and sign.**

Part of a series of finance agents. All data is synthetic, for the fictional **Lumina Streaming Co.** and a made-up credit agreement with a made-up agent bank.

> Python does the math. Claude does the judgment. A person approves every add-back and signs the certificate. Nothing is sent to a lender.

## Watch it run

[**Debt Covenant Monitor Step-by-Step Video**](media/Debt%20Covenant%20Monitor%20Step-by-Step%20Video.mp4) (narrated, 2 min 14 s): one Sep 30, 2026 test, step by step, from the terms check and tie-out through the add-back review, Adjusted EBITDA, the five covenant tests and the forecast that finds the downside breach, to the draft certificate. The screens are generic mock-ups of the repo's sample data, and the voice is Kokoro, an open-source text-to-speech model (Apache 2.0). For a quick look, the [30-second overview](media/Debt%20Covenant%20Monitor%20Overview%20Video.mp4) has music and no narration.

---

## The problem

A missed covenant is an event of default: lenders can charge a waiver fee, reprice the loan or call it. So every quarter the controller's team rebuilds the calculation in Excel from the trial balance, a debt schedule and a stack of add-back memos, and the CFO signs a certificate saying it's right. The division is easy. These parts are not:

- **The definitions are the agreement's, not GAAP's.** Content amortization stays in EBITDA, operating leases aren't debt, restricted cash doesn't net against debt, and fee amortization isn't cash interest.
- **Add-backs need judgment.** Each one has to fit a clause. Acquisition costs are capped at $2.5M, and restructuring plus synergies share a cap of 10% of EBITDA.
- **The real question is next quarter.** A pass today means little if the leverage maximum steps down from 3.50x to 3.25x in June 2027 and the downside forecast lands above it.

## Results on the sample data

Lumina at Sep 30, 2026, scored against the answer keys in [`data/`](data/):

| Check | Result |
|---|---|
| Add-back calls (clause or rejection) | **10 of 10** match, including both rejections |
| Adjusted EBITDA, four quarters to Sep 30, 2026 | **$59,712,950.00**, as in the answer key |
| Consolidated Total Net Debt | **$180,175,000.00**, as in the answer key |
| Covenant results, Q4 2025 to Q3 2026 (16 quarterly + FY2026 capex) | **17 of 17** match: ratio, limit, status and headroom |
| Forecast leverage, two scenarios x four quarters | **8 of 8** match |
| Downside breach at Jun 30, 2027 | Found, with an equity cure of **$3,673,062** or a paydown of **$11,937,450** |

What the judgment step is worth, on the same numbers:

| Approach | Leverage at Sep 30, 2026 | Reads as |
|---|---|---|
| No add-backs at all | 3.68x | A breach of the 3.50x maximum |
| Every add-back management proposed, no caps | 2.92x | 16.7% headroom, overstated by about a fifth |
| **This agent: agreement's clauses and caps** | **3.02x** | **Pass, 13.8% headroom** |

The saved calls in [`examples/sample-run/claude_calls.csv`](examples/sample-run/claude_calls.csv) were made in a Claude Code session that had seen the answer key, so treat 10 of 10 as a ceiling. A fresh `/addback-review` run is the honest test.

---

## 2-minute quick start

**You need:** Python 3.10+ and [Claude Code](https://docs.claude.com/en/docs/claude-code/overview). No packages to install (standard library only).

```bash
# 1. Get the code
git clone https://github.com/kamilkolacek/debt-covenant-monitor-agent.git
cd debt-covenant-monitor-agent

# 2. Run the whole thing on the reviewed sample calls (a second or two)
python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv
```

You'll see:

```
Tie-out: 35 of 35 required checks pass; 19 of 34 reviewer notes pass (details in tieout.md)

Covenants on 2026-09-30, add-back calls from examples/sample-run/approved_adjustments.csv
  Reported EBITDA    48,984,500.00   Adjusted EBITDA    59,712,950.00   Net debt   180,175,000.00
  LEV           3.02x vs max 3.50x        PASS    headroom  13.8%
  ICR           3.95x vs min 3.00x        PASS    headroom  31.8%
  FCCR          1.54x vs min 1.25x        PASS    headroom  23.0%
  LIQ      76,000,000 vs min 25,000,000   PASS    headroom 204.0%
  CAPEX    23,600,000 vs max 24,000,000   TIGHT   headroom   1.7%

Forecast leverage (four quarters ahead):
  base      2026-12 3.08x  2027-03 3.10x  2027-06 3.04x  2027-09 3.09x
  downside  2026-12 3.17x  2027-03 3.35x  2027-06 3.46x*  2027-09 3.61x*
  * breach

Review queue: 14 item(s) for a person
  FORECAST_BREACH   downside LEV    3,673,061.54  Plan the fix with the CFO before the quarter closes
  ...
```

To make your own add-back calls instead of using the saved ones:

```bash
# 3. Let Claude Code judge the add-backs (writes output/claude_calls.csv)
claude
> /addback-review

# 4. Read the calls, edit any you disagree with, then approve them with your name
python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "Q3 review"

# 5. Run again; it now uses data/approved_adjustments.csv
python3 -m covenant_monitor 2026-09-30

# Run the tests
python3 -m unittest discover tests -v
```

---

## What the outputs look like

Each run writes six files to `output/<test date>/`. A full set from the sample run is in [`examples/sample-run/2026-09-30/`](examples/sample-run/2026-09-30/).

| File | What it holds |
|---|---|
| `covenant_results.csv` | One row per covenant: actual, limit, pass, tight (under 10% headroom) or breach, headroom, and the dollar cushion ("Adjusted EBITDA can fall 8,234,379, or net debt can rise 28,820,325, before a breach") |
| `ebitda_bridge.md` | Net income to reported EBITDA to Adjusted EBITDA, one line per add-back with its clause, the caps applied and who approved the calls |
| `forecast_risk.csv` | Every covenant for every forecast quarter and scenario, the first quarter at risk, and the cure or paydown that would fix it |
| `review_queue.csv` | Every item a person must clear before the certificate is final: breaches first, then largest dollar effect |
| `compliance_certificate_draft.md` | The certificate in the Section 6.01(d) form, marked DRAFT, with each covenant's calculation and a reconciliation of every adjustment to net income. The no-default statement is a bracketed item for the CFO, and the signature block is blank |
| `tieout.md` | The run's checks, each PASS or FAIL, then the data tie-outs in detail |

The review queue for Sep 30, 2026:

| Flag | Item | Dollar effect | Why a person looks |
|---|---|---:|---|
| FORECAST_BREACH | downside leverage | 3,673,062 | 3.46x against the new 3.25x maximum at Jun 30, 2027 |
| FORECAST_BREACH | downside fixed charge coverage | 2,150,015 | 1.17x against 1.25x at Sep 30, 2027 |
| ADDBACK_JUDGMENT | ADJ-10 content amortization | 88,000,000 | Rejected: an operating cost under clause (d) |
| CURE_NEEDED | downside | 5,823,077 | The cure decision and timing are the board's and the CFO's |
| ADDBACK_JUDGMENT | ADJ-07 synergies | 3,000,000 | Rated medium: rests on management's good-faith projection |
| PRO_FORMA | ADJ-09 Northbeam pre-closing EBITDA | 2,100,000 | The acquired company's statements need a check |
| ADDBACK_JUDGMENT | ADJ-04 brand launch | 1,500,000 | Rejected: ordinary marketing |
| ADDBACK_JUDGMENT | ADJ-05 Kestrel deal fees | 900,000 | Rated medium: the deal closed after the test date |
| CAP_APPLIED | clause (h) | 571,550 | The 10% cap trims restructuring and synergies |
| TIGHT | capex | 400,000 | FY2026 projected at $23.6M against $24.0M |

Plus four forecast TIGHT rows (base and downside leverage, downside interest and fixed charge coverage).

---

## How it works

1. **Check the terms.** `covenant_terms.csv` is the structured copy of Section 7.11 the code runs on. Each run checks it against the agreement's own words: every limit, step-down date, cap and the cash netting cap. Any difference stops the run.
2. **Load and tie out.** Each trial balance must balance. Year-to-date income statement figures become quarters, and the debt schedule and cash detail tie back to accounts 2600, 1000 and 7000. A failed tie-out stops the run.
3. **Judge the add-backs.** `/addback-review` has Claude Code name the clause each proposed add-back fits, or say none does, quote the clause in a one-line reason, and rate itself high, medium or low. It never changes an amount, adds an item or drops one. A person approves the calls with `approve`; only approved calls reach the math.
4. **Calculate.** Adjusted EBITDA in the agreement's order: reported EBITDA, then clauses (e), (f), (g) with its $2.5M cap and pro forma, then the clause (h) bucket against 10% of that subtotal. Then net debt (principal, not the ledger's net-of-fees balance, less unrestricted cash up to $25M), cash interest without fee amortization, fixed charges, liquidity and fiscal-year capex with the 50% carry-forward.
5. **Project.** Roll the four-quarter Test Period forward one quarter at a time through each forecast scenario, apply the limit in force on each date, and size the equity cure (which counts for leverage and fixed charge coverage only, never reduces debt, and stays in the next three Test Periods) or the debt paydown for any breach.
6. **Draft and queue.** Write the certificate draft, the bridge, the forecast and the review queue, then the tie-out.

| Step | Python | Claude Code | Person |
|---|---|---|---|
| Covenant terms | Checks them against the agreement text | | Confirms once per agreement or amendment |
| Load and tie out | All of it | | Fixes a failed tie-out |
| Add-backs | Applies the caps | Proposes a call per item | Approves or changes each call |
| Ratios and forecast | All of it | | Reviews |
| Certificate | Fills in every number | | Confirms no default, signs, sends |

See [HUMAN_IN_THE_LOOP.md](HUMAN_IN_THE_LOOP.md) for every flag and how a reviewer clears the queue.

---

## Tests

95 tests with Python's built-in `unittest`, run with `python3 -m unittest discover tests -v`. The numbered ones follow the build plan:

1. Each trial balance balances, and the quarters built from year-to-date figures add back to the year-to-date totals.
2. `covenant_terms.csv` matches the agreement excerpt: every limit, step-down date and cap.
3. Debt and cash tie out: principal minus unamortized fees equals account 2600, and unrestricted plus restricted cash equals account 1000.
4. Hand-checked examples you can follow on paper: one quarter of Lumina's ledger, and both EBITDA caps on made-up numbers.
5. The add-back calls match the answer key 10 of 10, including both rejections, and the capped bucket is trimmed to $5,428,450.
6. Sep 30, 2026 Adjusted EBITDA is $59,712,950.00, net debt is $180,175,000.00, and every covenant result for Q4 2025 to Q3 2026 matches the answer key.
7. The base case breaches nothing; the downside breaches at Jun 30, 2027, with a cure of $3,673,062 or a paydown of $11,937,450.
8. The certificate draft says DRAFT, leaves the signature blank, and every number in it equals `covenant_results.csv`.

Plus checks that Claude can't change an amount, add an item or drop one; that approvals record who approved and are logged; that an unapproved add-back counts for nothing; that a mistyped step-down stops the run; that output CSVs escape spreadsheet formulas; and that the saved sample run matches a fresh one. Three tests are marked as expected failures: they document small problems in the sample data that change no covenant figure (see `tests/test_data.py`).

---

## The demo data

| File | What it holds |
|---|---|
| `data/credit_agreement_excerpt.md` | The synthetic agreement: definitions, Section 7.11 covenants, the equity cure and the certificate clause |
| `data/covenant_terms.csv` | The covenants as rows: formula parts, min or max, limit, step-down dates |
| `data/trial_balance_lumina_ytd.csv` | Lumina's consolidated trial balance on its 47-account standard chart, year to date, at 7 quarter-ends (Mar 2025 to Sep 2026) |
| `data/debt_schedule.csv` | Term loan, revolver, letters of credit, finance leases, cash interest and principal paid |
| `data/cash_and_capex.csv` | Unrestricted and restricted cash, capex and the part financed by leases, cash taxes, restricted payments |
| `data/ebitda_adjustments_proposed.csv` | Ten add-backs as management proposed them, some wrong on purpose |
| `data/forecast_quarterly.csv` | Base and downside forecast, Q4 2026 to Q3 2027 |
| `data/answer_key_*.csv` | The right call on each add-back, every covenant result and forward leverage by scenario |

The trial balance uses the same chart as [coa-mapping-agent](https://github.com/kamilkolacek/coa-mapping-agent), so Northbeam Audio (acquired Jul 1, 2026) and Kestrel Media (Oct 1, 2026) show up here as pro forma add-backs and deal costs. `tools/make_sample_data.py` builds the data and `tools/reference_calc.py` writes the answer keys independently of the agent.

---

## Client docs

[`client docs/`](client%20docs/) holds consulting materials built from the sample run, each as a PDF: an executive memo to the CFO, a controls and risk memo, a board presentation, a two-page covenant dashboard, a client pitch deck with a 4-week pilot, and an overview and instructions guide. The decks are also editable PowerPoint.

---

## Media

[`media/Debt Covenant Monitor Step-by-Step Video.mp4`](media/Debt%20Covenant%20Monitor%20Step-by-Step%20Video.mp4) is a narrated, 2 min 14 s walkthrough of the same run, one step at a time, with subtitles. Its screens are generic mock-ups of the sample data, its figures come from a fresh run of the code (`python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv`), and the voice is Kokoro (Apache 2.0) over an original music bed.

[`media/Debt Covenant Monitor Overview Video.mp4`](media/Debt%20Covenant%20Monitor%20Overview%20Video.mp4) is a 30-second overview of the agent on the sample data: the tie-out, the covenant tests at Sep 30, 2026, the add-back review, the forecast that finds the downside breach at Jun 30, 2027, and the draft compliance certificate. 1080p with an original score.

---

## Repo layout

```
CLAUDE.md                          agent instructions and hard rules
INSTRUCTIONS.md                    step-by-step guide to running it
HUMAN_IN_THE_LOOP.md               who decides what, the review queue, approvals
SECURITY.md                        how to report a problem, and how the agent handles data
.claude/commands/addback-review.md the /addback-review judgment step
covenant_monitor/                  the Python package
  data.py                          load the CSVs, year to date to quarters, Test Periods
  tieout.py                        data tie-outs and reviewer notes
  terms.py                         covenant terms, limits in force, the check against the agreement
  calc.py                          Adjusted EBITDA, net debt, the covenant tests
  review.py                        Claude's calls, the approve step, the review queue
  forecast.py                      the forecast roll-forward, cure and paydown sizing
  certificate.py                   the certificate draft and tieout.md
  safe_csv.py                      escapes spreadsheet formulas in output CSVs
  __main__.py                      command line: python3 -m covenant_monitor
data/                              synthetic inputs and the answer keys
examples/sample-run/               saved Claude calls, the approval, and a full run for Sep 30, 2026
client docs/                       memos, board presentation, dashboard, pitch deck and guide, as PDFs
media/                             a narrated step-by-step video and a 30-second overview
tools/                             the scripts that built the sample data and answer keys
tests/                             unittest tests, one file per build stage
```

---

## What it does not do

- **Sign or send anything.** The certificate is a draft. A Financial Officer confirms there is no default, signs it and sends it to the agent bank.
- **Write to a ledger.** It reads files and writes files. It has no connection to an ERP or a lender portal.
- **Read a credit agreement PDF.** The terms are typed into `covenant_terms.csv` and confirmed by a person per agreement; the agent checks them against the agreement text you give it.
- **Give legal advice.** Every agreement defines these terms differently. The sample agreement is made up, and nothing here is a legal reading of a real one.

Later versions could read definitions straight from an agreement PDF, handle amendments and waivers as dated versions, and pull the forecast from a planning tool such as Workday Adaptive Planning.

---

## Disclaimer

Demo project with synthetic data. It's not legal or accounting advice. Covenant definitions vary deal to deal; have counsel and your controller confirm the terms before relying on anything like this for a real compliance certificate. See [SECURITY.md](SECURITY.md) for how the agent handles data.

MIT License · Built by [Kamil Kolacek](https://www.linkedin.com/in/kamil-kolacek) with Claude Code.
