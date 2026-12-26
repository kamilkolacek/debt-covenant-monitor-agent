"""Command line.

Test the covenants on a quarter-end:
    python3 -m covenant_monitor 2026-09-30
    python3 -m covenant_monitor 2026-09-30 --approved examples/sample-run/approved_adjustments.csv

Approve Claude Code's add-back calls after a person has reviewed them
(writes data/approved_adjustments.csv and adds to data/approval_log.csv):
    python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name" --note "why"

Files written to output/<test date>/:
    covenant_results.csv   one row per covenant: actual, limit, pass/tight/breach,
                           headroom and the dollar cushion
    ebitda_bridge.md       net income to Consolidated Adjusted EBITDA, line by line
    forecast_risk.csv      each covenant for each forecast quarter and scenario, with the
                           equity cure or debt paydown that would fix a breach
    review_queue.csv       what a person must clear: breaches first, then largest dollar effect
    compliance_certificate_draft.md   the certificate in the Section 6.01(d) form, marked DRAFT,
                           with the no-default statement for the CFO and the signature left blank
    tieout.md              every check of the run, each marked PASS or FAIL
"""
import argparse
import sys
from pathlib import Path

from . import calc
from .calc import bridge_markdown, covenant_figures, fiscal_year_capex, test_covenants, write_results
from .data import (DATA_DIR, load_adjustments, load_cash_and_capex, load_debt_schedule,
                   load_forecast, load_trial_balances, quarter_ends)
from .forecast import forecast_flags, roll_forward, step_downs_soon, write_forecast
from .certificate import certificate_markdown, tieout_markdown
from .review import (APPROVED_FILE, approval_log_path, approve, build_review_queue, load_approved,
                     write_review_queue)
from .terms import check_against_agreement, load_terms
from .tieout import run_all

OUTPUT_DIR = Path("output")
CAPS = {"transaction": calc.TRANSACTION_COST_CAP, "clause_h_pct": calc.CLAUSE_H_CAP_PCT,
        "cash": calc.UNRESTRICTED_CASH_CAP}


def shown(path):
    """A path as the person typed it, or relative to where they are."""
    try:
        return str(Path(path).resolve().relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def run_approve(argv):
    p = argparse.ArgumentParser(prog="python3 -m covenant_monitor approve")
    p.add_argument("calls", help="a reviewed claude_calls.csv")
    p.add_argument("--by", required=True, help="the reviewer's name, recorded with every approval")
    p.add_argument("--note", default="", help="why, or what was changed")
    p.add_argument("--approved", default=APPROVED_FILE, type=Path, help="approved calls file to write")
    a = p.parse_args(argv)
    try:
        n = approve(a.calls, load_adjustments(), a.by, a.note, a.approved)
    except ValueError as err:
        print(f"Not approved: {err}")
        return 1
    print(f"Approved {n} add-back calls by {a.by.strip()} into {shown(a.approved)}")
    print(f"Logged in {shown(approval_log_path(a.approved))}")
    return 0


def main(argv):
    if argv and argv[0] == "approve":
        return run_approve(argv[1:])

    p = argparse.ArgumentParser(prog="python3 -m covenant_monitor")
    p.add_argument("test_date", help="quarter-end to test, e.g. 2026-09-30")
    p.add_argument("--approved", default=APPROVED_FILE, type=Path,
                   help="approved add-back calls (default data/approved_adjustments.csv)")
    p.add_argument("--out", default=OUTPUT_DIR, type=Path, help="folder for output files (default output/)")
    a = p.parse_args(argv)

    balances, _ = load_trial_balances()
    debt, cash = load_debt_schedule(), load_cash_and_capex()
    adjustments, terms = load_adjustments(), load_terms()
    if a.test_date not in balances:
        print(f"{a.test_date} is not a quarter-end in the data. Try one of: {', '.join(sorted(balances))}")
        return 1
    out = a.out / a.test_date
    out.mkdir(parents=True, exist_ok=True)

    # ---- the terms must match the agreement before anything is tested
    agreement = (DATA_DIR / "credit_agreement_excerpt.md").read_text(encoding="utf-8")
    terms_problems = check_against_agreement(terms, agreement, CAPS)
    if terms_problems:
        print("Stopping: covenant_terms.csv doesn't match the credit agreement:")
        for problem in terms_problems:
            print(f"  {problem}")
        return 1

    # ---- stage 1: tie-out
    checks = run_all(balances, debt, cash, adjustments)
    required = [c for c in checks if c["required"]]
    failed = [c for c in required if c["status"] == "fail"]
    notes = [c for c in checks if not c["required"]]
    print(f"Tie-out: {len(required) - len(failed)} of {len(required)} required checks pass; "
          f"{sum(c['status'] == 'pass' for c in notes)} of {len(notes)} reviewer notes pass "
          f"(details in tieout.md)")
    if failed:
        for c in failed:
            print(f"  FAIL {c['period']} {c['check']}: difference {c['difference']:,.2f}")
        print("Stopping: fix the data before testing covenants.")
        return 1

    # ---- approved add-back calls
    calls = load_approved(a.approved)
    if not calls:
        print(f"\nNo approved add-back calls in {shown(a.approved)}.")
        print("  1. In Claude Code, run /addback-review (writes output/claude_calls.csv).")
        print('  2. Read the calls, then: python3 -m covenant_monitor approve output/claude_calls.csv --by "Your Name"')
        print("  To try the reviewed sample instead: add --approved examples/sample-run/approved_adjustments.csv")
        return 1
    missing = [x["adjustment_id"] for x in adjustments if x["adjustment_id"] not in calls]

    # ---- stage 2: covenants
    try:
        figures = covenant_figures(balances, debt, cash, a.test_date, adjustments, calls)
    except ValueError as err:
        print(f"Can't test covenants on {a.test_date}: {err}")
        return 1
    capex = fiscal_year_capex(cash, a.test_date) if a.test_date[:4] != "2025" else None
    results = test_covenants(figures, terms, a.test_date, capex)
    write_results(results, out / "covenant_results.csv")
    (out / "ebitda_bridge.md").write_text(bridge_markdown(figures, calls_source=f"{shown(a.approved)}, approved by "
                                       + ", ".join(sorted({c["approved_by"] for c in calls.values()}))), encoding="utf-8")

    # ---- stage 4: forecast (only from the last actual quarter, where the forecast starts)
    paths = []
    if a.test_date == quarter_ends(balances)[-1]:
        forecast = load_forecast()
        for scenario in sorted({r["scenario"] for r in forecast}):
            paths.append(roll_forward(balances, debt, cash, adjustments, calls, forecast, terms,
                                      a.test_date, scenario))
        write_forecast(paths, out / "forecast_risk.csv")
    forecast_items = forecast_flags(paths, step_downs_soon(terms, a.test_date)) if paths else []

    # ---- stage 3: review queue
    queue = build_review_queue(figures, results, calls, checks, forecast_items=forecast_items)
    write_review_queue(queue, out / "review_queue.csv")

    # ---- stage 5: certificate draft and tie-out
    certificate = certificate_markdown(figures, results, queue)
    (out / "compliance_certificate_draft.md").write_text(certificate, encoding="utf-8")
    tieout_text = tieout_markdown(checks, terms_problems, figures, results, certificate, calls, adjustments, queue)
    (out / "tieout.md").write_text(tieout_text, encoding="utf-8")

    e = figures["ebitda"]
    print(f"\nCovenants on {a.test_date}, add-back calls from {shown(a.approved)}")
    if missing:
        print(f"  Not approved yet, counted as nothing: {', '.join(missing)}")
    print(f"  Reported EBITDA {e['reported']:>16,.2f}   Adjusted EBITDA {e['adjusted']:>16,.2f}"
          f"   Net debt {figures['net_debt']:>16,.2f}")
    for r in results:
        money = r["covenant_id"] in ("LIQ", "CAPEX")
        actual = f"{r['actual']:,.0f}" if money else f"{r['actual']:.2f}x"
        limit = f"{r['limit']:,.0f}" if money else f"{r['limit']:.2f}x"
        print(f"  {r['covenant_id']:<6} {actual:>12} vs {r['comparator']} {limit:<12} "
              f"{r['status'].upper():<7} headroom {r['headroom_pct']:5.1f}%")
    if paths:
        print("\nForecast leverage (four quarters ahead):")
        for path in paths:
            line = "  ".join(f"{p['period_end'][:7]} {p['results']['LEV']['actual']:.2f}x"
                             f"{'*' if p['results']['LEV']['status'] == 'breach' else ''}" for p in path)
            print(f"  {path[0]['scenario']:<9} {line}")
        print("  * breach")
    else:
        print(f"\nNo forecast: it starts after the last actual quarter, {quarter_ends(balances)[-1]}.")
    print(f"\nReview queue: {len(queue)} item(s) for a person")
    for q in queue:
        print(f"  {q['flag']:<17} {q['item']:<11} {q['dollar_effect']:>15,.2f}  {q['action_needed']}")
    fails = tieout_text.split("## Data checks")[0].count("| FAIL |")  # the run's checks, not reviewer notes
    print(f"\nTie-out: {'all checks pass' if not fails else f'{fails} check(s) FAIL, see tieout.md'}")
    written = ["covenant_results.csv", "ebitda_bridge.md"] + (["forecast_risk.csv"] if paths else []) + \
              ["review_queue.csv", "compliance_certificate_draft.md", "tieout.md"]
    print(f"Wrote {', '.join(written)} to {shown(out)}")
    print("The certificate is a DRAFT: clear the review queue, confirm Part 1, and have a Financial Officer sign.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
