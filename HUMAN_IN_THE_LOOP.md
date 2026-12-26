# Human in the loop

debt-covenant-monitor-agent drafts a covenant compliance package. People decide whether it's
right, and only a Financial Officer can sign the certificate. This page says where a person must
decide, what goes to the review queue and why, how a reviewer approves or changes an add-back
call, and what the agent never does on its own.

## Who decides what

| Decision | Who | How |
|---|---|---|
| Confirm `covenant_terms.csv` against the signed agreement, and again after any amendment or waiver | **A person** | Edit the file; every run then checks it against `data/credit_agreement_excerpt.md` |
| Tie out the data and calculate every covenant | Python | `covenant_monitor/`, the same answer to the cent every time |
| Propose a clause for each add-back, or reject it | Claude Code | `/addback-review`, writing `output/claude_calls.csv` |
| Approve, change or reject each add-back call | **A person** | Edit the calls, then `python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "..."` |
| Decide on an equity cure or a debt paydown | **The board and the CFO** | The agent only sizes them |
| Confirm there is no Default, sign and send the certificate | **A Financial Officer** | Outside this repo |

## The four gates, in order

1. **Terms sign-off.** The run stops if `covenant_terms.csv` differs from the agreement text: a
   limit, a step-down date, a cap or the cash netting cap (`TERMS_MISMATCH`).
2. **Add-back approval.** Only approved calls reach the math. An add-back with no approved call
   counts for nothing and goes to the review queue.
3. **Review queue cleared.** The certificate says DRAFT and names the number of open items until
   every item is cleared.
4. **CFO signature.** The certificate's no-default statement is a bracketed item for the CFO to
   confirm, and the signature block is blank.

## What the agent never does on its own

- **Sign, date or send a certificate.** It has no way to reach a lender or the agent bank.
- **Approve its own work.** Approval is a separate command a person runs. `/addback-review`
  doesn't run it.
- **Change management's numbers.** Claude names a clause or rejects an item. It can't change an
  amount, add an item or drop one; the approve step refuses a calls file that does.
- **Decide on a cure.** It sizes the equity cure and the debt paydown; the decision and the timing
  are the board's and the CFO's.
- **Write to a ledger.** It reads files and writes files.

## What goes to the review queue, and why

`output/<test date>/review_queue.csv`: data problems and breaches first, then the largest dollar
effect first.

| Flag | When | Why a person looks |
|---|---|---|
| `TERMS_MISMATCH` | `covenant_terms.csv` differs from the agreement text | The run stops: the limits could be wrong |
| `TIEOUT_FAIL` | A trial balance doesn't balance, or debt, cash or interest doesn't tie | The run stops: the inputs are wrong |
| `BREACH` | A covenant fails on the test date | It's a Default unless cured or waived |
| `FORECAST_BREACH` | A scenario breaches in the next four quarters | Time to plan the fix |
| `ADDBACK_JUDGMENT` | Claude rated a call medium or low, said no clause fits, or the item has no approved call | Rejections and disputed readings carry the most risk of a wrong certificate |
| `CURE_NEEDED` | A cure was sized for a forecast breach | The board and the CFO decide whether and when |
| `PRO_FORMA` | An acquired company's pre-closing EBITDA is added | Its statements must satisfy the agent bank |
| `CAP_APPLIED` | A cap trimmed the clause (g) or clause (h) bucket | Management will ask why its number shrank |
| `TIGHT` | Headroom under 10%, actual or forecast | Little room before a breach |
| `STEP_DOWN_SOON` | A limit changes within the next two quarter-ends | The forecast should be read against the new limit |

## How a reviewer works the add-backs

1. Run `/addback-review` in Claude Code. It writes `output/claude_calls.csv` with a clause, a
   rating and a reason quoting the agreement for each add-back.
2. Read every call. To change one, edit its `clause` (`e`, `f`, `g`, `h`, `pro_forma` or `none`)
   and, if you like, its `reason`. Leave the amount, date and description as they are.
3. Approve with your name and a note:
   `python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "why"`.
   The calls are saved to `data/approved_adjustments.csv` with your name, the date and the note,
   and each one is added to `data/approval_log.csv` as new, changed (with the previous clause) or
   the same. The command won't run without a name.
4. Run `python3 -m covenant_monitor <test date>` and work the review queue.
5. Check `tieout.md`: every check at the top should say PASS.

## How the certificate gets finished

The agent stops at a draft. To finish it, outside this repo: clear the review queue, have the CFO
confirm or complete Part 1 (no Default), move the numbers into your company's certificate form if
it differs, have a Financial Officer sign and date it, and send it to the agent bank by the due
date the draft shows (45 days after a quarter-end, 90 after the fiscal year-end).
