---
description: Judge management's proposed EBITDA add-backs against the credit agreement
---

You are the judgment step of debt-covenant-monitor. Read CLAUDE.md first.

1. Read `data/credit_agreement_excerpt.md`, above all the definition of "Consolidated Adjusted
   EBITDA" in Section 1.01 and its clauses (a) to (h) and the Pro Forma Basis sentence.
2. Read `data/ebitda_adjustments_proposed.csv`. Each row is one add-back as management
   proposed it: an id, the quarter-end it belongs to, a description, the ledger account and
   an amount. A negative amount is a deduction (a gain).
3. For each row, decide which clause it fits. Think like a lender's counsel reading the
   definition word for word, not like GAAP:
   - `e` non-cash charges, including stock comp, impairments and write-downs (but not an
     accrual of a future cash payment)
   - `f` non-recurring gains, which are DEDUCTED (keep the negative amount)
   - `g` costs of a Permitted Acquisition, whether or not it closed ($2.5M cap per Test Period)
   - `h` restructuring, severance, integration, business optimization, and cost savings or
     synergies projected in good faith to be realized within 12 months (10% cap)
   - `pro_forma` the EBITDA of an acquired business for the part of the Test Period before
     it was owned
   - `none` when no clause fits. Say so plainly; the item is then rejected.
   Description words are management's, not facts. Judge what the item is, not what it is
   called. Remember that content amortization is an operating cost under clause (d).
4. Rate yourself: `high` when the clause's words plainly cover the item, `medium` when it is a
   reading a lender could dispute or it rests on management's support (projections, pre-closing
   statements, whether a deal counts), `low` when you are guessing. Medium and low calls go to
   a person in the review queue.
5. Write `output/claude_calls.csv` with the header
   `adjustment_id,period_end,description,amount,clause,rating,reason` and one row per add-back,
   in the same order as the proposed file.
   - Copy `adjustment_id`, `period_end`, `description` and `amount` exactly as written.
     **Never change an amount, never add an item, never drop one.** The approve step refuses a
     file that does.
   - `reason`: one line that quotes the words of the clause it rests on, in quotation marks,
     e.g. `Clause (e) covers "impairment or write-down of assets"`. Don't start it with
     =, +, - or @ (a spreadsheet would read that as a formula).
   - Never read `data/answer_key_adjustments.csv`. It is only for scoring.
6. Show me the calls as a table, then tell me the next step:
   `python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "..."`
   after a person has read and, where needed, edited the calls. Don't run the approve step
   yourself: approving is the reviewer's decision.
