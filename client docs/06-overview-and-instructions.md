# Overview and Instructions: Debt Covenant Monitor Agent

Dec 26, 2026 · Kamil Kolacek

*A guide for the finance team that runs the agent each quarter: what it does, what to prepare, how to run it, how to review what it produces and how to finish the certificate. Every example uses the synthetic sample data for the fictional Lumina Streaming Co.*

## What it is

The debt covenant monitor tests a borrower against the financial covenants in its credit agreement every quarter. It builds Adjusted EBITDA the way the agreement defines it, shows the headroom and the dollar cushion on each covenant, projects the next four quarters from the forecast, sizes the equity cure for any breach, and drafts the compliance certificate for the CFO to review and sign.

- **Python does the math**: tie-outs, Adjusted EBITDA, net debt, the five covenants, the forecast and the cure sizing. Same answer to the cent every time.
- **Claude Code does the judgment**: it reads the agreement's definitions and proposes which clause each of management's add-backs fits, or rejects it, with a quoted reason.
- **People decide**: a reviewer approves every add-back call, the CFO confirms there is no Default, and a Financial Officer signs and sends the certificate.

## Who does what each quarter

| Role | Each quarter |
| --- | --- |
| Preparer (FP&A or accounting) | Gathers the inputs, runs the agent, runs /addback-review, works the review queue |
| Approver (controller) | Reads every add-back call, changes any it disagrees with, approves with a name |
| Terms owner (treasury or legal) | Confirms the covenant terms file once per agreement and after any amendment |
| CFO and a Financial Officer | Reviews the queue and forecast, confirms no Default, signs and sends |

## What to prepare

All inputs are CSV or Markdown files in `data/`. On a real engagement they live in a private copy of the repository.

| File | What it holds | Where it usually comes from |
| --- | --- | --- |
| `credit_agreement_excerpt.md` | The definitions, Section 7.11 covenants, the equity cure and the certificate clause, as text | The signed agreement and any amendments |
| `covenant_terms.csv` | Each covenant as a row: formula parts, min or max, limit, step-down dates, caps | Typed once from the agreement; checked against it every run |
| `trial_balance_lumina_ytd.csv` | Consolidated trial balance, year to date, at each quarter-end | The ERP's closed-period trial balance |
| `debt_schedule.csv` | Term loan, revolver, letters of credit, finance leases, cash interest, principal paid | Treasury's debt schedule |
| `cash_and_capex.csv` | Unrestricted and restricted cash, capex and the part financed by leases, cash taxes, restricted payments | Treasury and the fixed asset register |
| `ebitda_adjustments_proposed.csv` | Each add-back management proposes, with its amount and quarter | The controller's add-back memo |
| `forecast_quarterly.csv` | Base and downside forecast for the next four quarters | The planning model, for example Workday Adaptive Planning |

## How to run it

You need Python 3.10 or later and Claude Code. There is nothing to install.

```
# 1. Get the code
git clone https://github.com/kamilkolacek/debt-covenant-monitor-agent.git
cd debt-covenant-monitor-agent

# 2. Let Claude Code judge the add-backs (writes output/claude_calls.csv)
claude
> /addback-review

# 3. Read the calls, edit any you disagree with, then approve them with your name
python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "Q3 review"

# 4. Run the quarter
python3 -m covenant_monitor 2026-09-30
```

To see a full run on the sample data without step 2 and 3, use the reviewed sample calls:

```
python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv
```

## The six files it writes

Each run writes to `output/<test date>/`.

| File | Read it for |
| --- | --- |
| `tieout.md` | Start here. Every check at the top must say PASS before anything else matters |
| `covenant_results.csv` | Each covenant's actual, limit, status (pass, tight under 10% headroom, or breach), headroom and dollar cushion |
| `ebitda_bridge.md` | Net income to reported EBITDA to Adjusted EBITDA, every add-back with its clause, the caps and who approved |
| `forecast_risk.csv` | Every covenant for every forecast quarter and scenario, the first quarter at risk, the cure or paydown that fixes it |
| `review_queue.csv` | Every item a person must clear, breaches and data problems first, then largest dollar effect |
| `compliance_certificate_draft.md` | The certificate in the agreement's form, marked DRAFT, with each calculation and a reconciliation of every adjustment |

## How to review

Work in this order. On the sample, the queue for Sep 30, 2026 has 14 items.

1. **Tie-out.** Open `tieout.md`. If the terms check or any required tie-out failed, the run stopped; fix the input and run again.
2. **Add-back calls.** For each line in `claude_calls.csv`, read the quoted clause. Change the `clause` column if you disagree (e, f, g, h, pro_forma or none). Never change an amount, date or description; the approve step refuses a file that does.
3. **Approve.** Run the approve command with your name and a note. Only approved calls reach the math; an add-back with no approved call counts for nothing.
4. **Queue.** Clear each item in `review_queue.csv`. The flags tell you what to do:

| Flag | What to do |
| --- | --- |
| TERMS_MISMATCH, TIEOUT_FAIL | The run stopped. Fix the terms file or the input |
| BREACH | Tell the CFO now. It is a Default unless cured or waived |
| FORECAST_BREACH, CURE_NEEDED | Bring to the CFO; the cure or paydown decision is the board's and the CFO's |
| ADDBACK_JUDGMENT | Confirm the rejection with management, or get the support behind a medium or low call |
| PRO_FORMA | Check the acquired company's statements behind the amount |
| CAP_APPLIED | Explain to management why its number was trimmed |
| TIGHT, STEP_DOWN_SOON | Tell the CFO; watch it next quarter |

5. **Read the forecast.** Look at the first quarter at risk in each scenario and the limit in force on that date, not today's.

## How to finish the certificate

The agent stops at a draft. Outside the agent, the company:

1. Clears every item in the review queue.
2. Has the CFO confirm or complete Part 1, the statement that no Default has occurred.
3. Moves the numbers into the company's own certificate form if it differs.
4. Has a Financial Officer sign and date it.
5. Sends it to the agent bank by the due date on the draft: 45 days after a quarter-end, 90 days after the fiscal year-end. For Sep 30, 2026 that is Nov 14, 2026.

## Setting it up for a new credit agreement

1. Replace `credit_agreement_excerpt.md` with the new agreement's definitions, covenants, cure and certificate sections.
2. Type the covenants into `covenant_terms.csv` and have the terms owner confirm them. Every run checks them against the agreement text.
3. Check the definitions the code follows against the new agreement: what counts as debt, the cash netting cap, which amortization is added back, the add-back caps and their order. Where they differ, the code needs a change before the first live quarter.
4. Run the last signed quarter as a blind test and compare every figure with the certificate the company actually sent.

## Limits

- It does not sign or send anything, and it has no connection to a lender, portal or ledger.
- It does not read a credit agreement PDF; the terms are typed and then checked against the text.
- It is not legal advice. Every agreement defines these terms differently, and counsel should confirm the reading of a real one.
- The sample add-back result, 10 of 10, is a ceiling: the saved calls were made in a session that had seen the answer key.
