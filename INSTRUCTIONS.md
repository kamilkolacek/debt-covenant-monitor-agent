# Instructions: Debt Covenant Monitor Agent

A step-by-step guide for controllers and finance teams. You type a few commands, check how Claude read each EBITDA add-back, and approve the calls under your name.

For what the agent does and its results on the sample data, see the [README](README.md). For who decides what, see [HUMAN_IN_THE_LOOP.md](HUMAN_IN_THE_LOOP.md).

## 1. What you need

- **Python 3.10 or later.** Check with `python3 --version`.
- **Claude Code**, for the add-back judgment step. See [Claude Code](https://docs.claude.com/en/docs/claude-code/overview).
- **Git**, to download the repo.

There are no packages to install. Everything uses Python's standard library.

## 2. Install

```bash
git clone https://github.com/kamilkolacek/debt-covenant-monitor-agent.git
cd debt-covenant-monitor-agent
python3 -m unittest discover tests      # should end with "OK (expected failures=3)"
```

Run every command in this guide from the `debt-covenant-monitor-agent` folder. The three expected failures are known issues in the sample data that change no covenant figure (see [data/README.md](data/README.md)).

## 3. Try it on the saved calls first

```bash
python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv
```

This tests the made-up Lumina Streaming Co. using add-back calls that are already approved, and writes the results to `output/2026-09-30/`.

## 4. Judge the add-backs yourself

1. Start Claude Code in the repo folder with `claude`, then run `/addback-review`. It writes `output/claude_calls.csv`: one row per add-back with a clause, a rating and a reason.
2. Read every call. To change one, edit its `clause` (`e`, `f`, `g`, `h`, `pro_forma` or `none`) and, if you like, its `reason`. Leave the amount, date and description as they are.
3. Approve with your name:

   ```bash
   python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "Q3 review"
   ```

   This writes `data/approved_adjustments.csv` and adds to `data/approval_log.csv`.
4. Run the test:

   ```bash
   python3 -m covenant_monitor 2026-09-30
   ```

Without approved calls, this command stops and tells you what to do next.

## 5. Read the results

Files are in `output/<test date>/`. Start with these:

| Order | File | What to check |
|---|---|---|
| 1 | `tieout.md` | Every check at the top says PASS |
| 2 | `review_queue.csv` | Every item a person must clear, breaches first |
| 3 | `covenant_results.csv` | Actual, limit, status and headroom for each covenant |
| 4 | `ebitda_bridge.md` | How net income becomes Adjusted EBITDA, and who approved the calls |
| 5 | `forecast_risk.csv` | Covenants in future quarters (written only for the latest quarter-end) |
| 6 | `compliance_certificate_draft.md` | The draft for a Financial Officer to confirm and sign |

The certificate is always a draft. Confirming there is no Default, signing and sending it happen outside this repo.

## 6. Test an earlier quarter

```bash
python3 -m covenant_monitor 2025-12-31 --approved examples/sample-run/approved_adjustments.csv
```

Give a quarter-end that is in the trial balance. A full Test Period needs four quarters, so the earliest ones can't be tested; the command says why. Earlier quarters get no forecast.

## 7. Change the data

The sample data and its layout are described in [data/README.md](data/README.md). The code is written around the sample: Lumina's chart of accounts, the clauses of its credit agreement and the borrower name. Using it for a real borrower means changing the code as well as the CSV files, and confirming `data/covenant_terms.csv` against the signed agreement.

Do not commit real company data, credit agreements or lender information to a public copy of this repo. See [SECURITY.md](SECURITY.md).

## 8. If something stops the run

| Message | What to do |
|---|---|
| `covenant_terms.csv doesn't match the credit agreement` | Fix the term it names, in the CSV or the agreement text |
| `fix the data before testing covenants` | A trial balance, debt, cash or interest tie-out failed; correct the input file |
| `No approved add-back calls` | Do section 4, or use the saved calls as in section 3 |
| `is not a quarter-end in the data` | Use one of the dates the message lists |
| `Not approved: ...` | Fix what the message lists (for example a changed amount, or an added or dropped item), then approve again |
