# Controls and Risk Memo: Debt Covenant Monitor Agent

Dec 26, 2026 · Kamil Kolacek

**To:** [Client Name] Internal Audit, Treasury and the Audit Committee
**From:** Kamil Kolacek
**Re:** Control design of the debt covenant monitor ahead of a pilot

*This memo assesses control design only, on synthetic sample data for the fictional Lumina Streaming Co. It is not an audit opinion, legal advice or accounting advice.*

The covenant monitor is a preparer's tool inside an existing control: the quarterly covenant calculation and the compliance certificate a Financial Officer signs. It drafts the calculation, the forecast and the certificate, but it cannot sign, send, approve its own judgment or write to a ledger. Every add-back reaches the math only after a named person approves it, and the run stops if the covenant terms or the input data do not tie. The main residual risks are a wrong reading of the agreement that a reviewer accepts, an approver's name that is typed rather than tied to a login, and covenant terms that must be kept current by hand after any amendment.

## Where the agent sits in the quarter-end process

The agent replaces the preparer's Excel rebuild of the covenant calculation. It does not replace the controller's review, the CFO's statement that there is no Default, or the signature.

| Step | Who | What happens | Stops the run if |
| --- | --- | --- | --- |
| 1. Terms check | Python | Compares the structured covenant terms with the agreement's own words: limits, step-down dates, caps, cash netting cap | Any term differs (TERMS_MISMATCH) |
| 2. Tie-out | Python | Each trial balance balances; quarters rebuild year to date; debt, cash and interest tie to accounts 2600, 1000 and 7000 | Any required check fails (TIEOUT_FAIL) |
| 3. Add-back judgment | Claude Code | Names the clause each proposed add-back fits, or rejects it, quotes the clause and rates itself | Not a stop; output is a proposal only |
| 4. Approval | A named person | Reads, changes and approves each call; the approval is logged | No name is given |
| 5. Calculation and forecast | Python | Adjusted EBITDA in the agreement's order, net debt, the five covenants, four forecast quarters, cure sizing | Not a stop |
| 6. Draft and queue | Python | Certificate draft, EBITDA bridge, forecast, review queue, tie-out report | Not a stop; the draft stays marked DRAFT |
| 7. Sign and send | A Financial Officer | Clears the queue, confirms no Default, signs, sends to the agent bank | Outside the agent |

## Control matrix

| Objective | Risk | Control in the agent | Control the client adds | Evidence |
| --- | --- | --- | --- | --- |
| Correct terms | A limit, step-down or cap is typed wrong, or an amendment is missed | Every run checks the terms file against the agreement text and stops on any difference | Treasury or legal confirms the terms file per agreement and after every amendment or waiver | covenant_terms.csv, tieout.md |
| Complete and accurate inputs | The calculation uses a trial balance or debt schedule that does not tie | 35 required tie-outs; any failure stops the run | Controller confirms the inputs are the closed-period files | tieout.md |
| Definitions followed | GAAP figures are used where the agreement defines them differently | Debt is principal, not the net-of-fees ledger balance; only unrestricted cash nets, capped at $25M; fee amortization is excluded from cash interest; content amortization stays in EBITDA | Counsel confirms the definitions when the agent is set up for a new agreement | calc.py, ebitda_bridge.md |
| Valid add-backs | An add-back is counted that no clause allows, or a cap is missed | Each call must name a clause; caps applied in the agreement's order; unapproved items count for nothing | Reviewer reads every call; management supplies support for medium-rated calls and pro forma amounts | claude_calls.csv, approved_adjustments.csv, review_queue.csv |
| Authorization | Claude's calls are used without review | Approval is a separate command that will not run without a name; running the agent approves nothing | Approver is not the preparer; write access to approval files is restricted | approved_adjustments.csv, approval_log.csv |
| Judgment cannot change the numbers | The AI step alters an amount, adds an item or drops one | The approve step refuses any calls file whose items or amounts differ from management's list | None needed | Tests in test_review.py |
| Forward risk visible | A coming breach is noticed only at quarter-end | Four-quarter forecast per scenario, limit in force on each date, cure and paydown sized, FORECAST_BREACH leads the queue | CFO reviews the forecast with the board each quarter, monthly when a breach is forecast | forecast_risk.csv, review_queue.csv |
| Certificate accuracy | The signed certificate differs from the calculation | The run checks that every covenant result appears in the draft and that the bridge foots | Financial Officer compares the draft with the company's certificate form before signing | compliance_certificate_draft.md, tieout.md |
| No unauthorized delivery | A draft reaches the lender before review | The draft says DRAFT: NOT FOR DELIVERY, leaves the no-default statement bracketed and the signature blank; no connection to any lender or portal | Delivery stays in the company's existing process | compliance_certificate_draft.md |
| Posting | A covenant figure flows into the ledger | Files only; no ERP connection | Not applicable | Not applicable |

## Segregation of duties

| Role | Does | Must not |
| --- | --- | --- |
| Preparer (FP&A or accounting) | Prepares inputs, runs the agent and the judgment step, works the review queue | Approve the add-back calls alone |
| Approver (controller or assistant controller) | Reviews every call and the queue; runs the approve step | Prepare the same quarter's calls |
| Terms owner (treasury or legal) | Keeps the covenant terms file current with the signed agreement and any amendment | Approve add-backs in the same cycle as a terms change |
| Financial Officer | Confirms no Default, signs and sends the certificate; decides on cures with the board | Sign before the review queue is cleared |

## Data handling

| Step | Where it runs | What leaves the machine |
| --- | --- | --- |
| Terms check, tie-out, calculation, forecast, certificate, approval | Locally, standard-library Python, no network calls, no API key | Nothing |
| Judgment step (Claude Code /addback-review) | Claude Code session on the same machine | The agreement's definitions and management's proposed add-backs, with descriptions and amounts, sent to Anthropic's model under the client's Claude account terms |

Credit agreements usually carry confidentiality terms. Before a real agreement goes through the judgment step, the client should confirm that its confidentiality terms and AI policy allow it. Real agreements, trial balances and outputs belong in a private copy of the repository, never the public one.

## Audit trail

| Recorded today | File |
| --- | --- |
| The terms check and every required tie-out, pass or fail, with ledger and schedule amounts | tieout.md |
| Claude's clause, self-rating and quoted reason for each add-back | claude_calls.csv |
| Each approved call with the approver's name, date and note | approved_adjustments.csv |
| One line per call per approval: time, approver, previous and new clause, and whether it was new, changed or unchanged | approval_log.csv |
| Net income to Adjusted EBITDA, every add-back, its clause, the caps applied and who approved | ebitda_bridge.md |
| Every covenant with actual, limit, headroom and dollar cushion | covenant_results.csv |
| Every forecast quarter and scenario, with cure and paydown amounts | forecast_risk.csv |
| Every item a person must clear, breaches first, then by dollar effect | review_queue.csv |

## AI-specific risks

| Risk | How it could happen | Mitigation in the design | Residual risk |
| --- | --- | --- | --- |
| Wrong reading of a clause | Claude fits an add-back to a clause that does not cover it | Every call quotes the clause; medium and low calls and every rejection lead the queue; a person approves each call | A confident wrong call that the reviewer accepts. Counsel should confirm readings in the first quarters |
| Instructions hidden in data | An add-back description contains text meant to steer Claude | Claude cannot change amounts or items; every call is visible and approved by a person | Low, since nothing is posted or sent; reviewers should flag any description that reads like an instruction |
| Spreadsheet formulas in text | A description starting with =, +, - or @ runs as a formula when a CSV is opened | Text cells starting with those characters, a tab or a carriage return get a leading apostrophe in every output CSV | Low |
| Different calls between runs | A new judgment run reads a clause differently | Approved calls are saved and reused; the log records any change and the previous clause | Keep each quarter's approved calls with the run evidence |
| Overstated accuracy | Sample results are read as a promise | The 10 of 10 sample result is labeled a ceiling because the saved calls were made after the answer key was seen | A pilot's blind test on the client's own past quarter is the real measure |

## Gaps and remediation

| Gap | Status | Control now | Next step | Needed by |
| --- | --- | --- | --- | --- |
| Approver's name is typed, not tied to a login | Open | Approval needs a name, and every approval is logged | Restrict write access to the approval files, or tie approval to a login | Production |
| Covenant terms are typed by hand from the agreement | Open | Every run checks the terms file against the agreement text | Terms owner signs off the file per agreement and amendment; keep amendments as dated versions | Pilot |
| Run outputs are overwritten when a quarter is rerun | Open | Outputs go to a folder per test date | Archive each final run with the signed certificate | Pilot |
| No enforced separation of duties | Open | Role separation and restricted folder access | Not in scope for a file-based tool; rely on client access controls | Pilot |
| Finance leases cannot be tied to the ledger in the sample data | Sample only | Finance lease principal comes from the debt schedule; the tie-out reports it as a reviewer note | On client data, add a lease subledger tie-out | Pilot |
| Forecast quality depends on the planning model | Open | Base and downside scenarios run side by side; tight headroom is flagged | Agree the scenarios with FP&A each quarter; add an upside or lender case if needed | Pilot |
