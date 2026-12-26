"""Stage 1 tie-outs: does the sample data agree with itself before any covenant math?

Each check returns a dict:
    {"check": "...", "period": "2026-09-30", "expected": 1.0, "actual": 1.0,
     "difference": 0.0, "status": "pass" or "fail"}

"Expected" is the ledger figure and "actual" is what the supporting schedule
says, so the difference reads as "schedule minus ledger".

Required checks (the scope's tests 1 and 3) must all pass before stage 2.
Rollforward checks look at whether the schedules move the way their own
columns say they should. They don't change any covenant figure, so a failure
there is a note for the reviewer, not a stop.
"""
from .data import (is_income_statement, load_adjustments, load_cash_and_capex,
                   load_debt_schedule, load_trial_balances, net_income, quarter,
                   quarter_ends, test_period, total_balance)

TOLERANCE = 0.01  # one cent


def _check(name, period, expected, actual, required=True):
    difference = round(actual - expected, 2)
    return {
        "check": name, "period": period,
        "expected": round(expected, 2), "actual": round(actual, 2),
        "difference": difference,
        "status": "pass" if abs(difference) <= TOLERANCE else "fail",
        "required": required,
    }


def check_trial_balances(balances):
    """Test 1a: debits equal credits at every quarter-end."""
    return [_check("Trial balance balances (debits minus credits)", p, 0.0, total_balance(balances[p]))
            for p in quarter_ends(balances)]


def check_quarters_add_to_ytd(balances):
    """Test 1b: the quarters we built add back to the year-to-date balance,
    account by account, at every quarter-end."""
    out = []
    periods = quarter_ends(balances)
    for p in periods:
        same_year = [q for q in periods if q[:4] == p[:4] and q <= p]
        worst = 0.0
        for account, ytd in balances[p].items():
            if not is_income_statement(account):
                continue
            rebuilt = sum(quarter(balances, q)[account] for q in same_year)
            if abs(rebuilt - ytd) > abs(worst):
                worst = rebuilt - ytd
        out.append(_check("Quarters add back to year to date (largest gap, any account)", p, 0.0, worst))
    return out


def check_debt_and_cash(balances, debt, cash):
    """Test 3: the ledger agrees with the debt schedule and the cash detail.

    Account 2600 shows the term loan and revolver NET of unamortized fees,
    as a credit (negative). Account 1000 holds unrestricted and restricted cash.
    """
    out = []
    for p in quarter_ends(balances):
        d, c = debt[p], cash[p]
        ledger_debt = -balances[p]["2600"]
        schedule_debt = d["term_loan_principal"] + d["revolver_drawn"] - d["unamortized_financing_fees"]
        out.append(_check("Account 2600 = term loan + revolver - unamortized fees", p, ledger_debt, schedule_debt))
        ledger_cash = balances[p]["1000"]
        schedule_cash = c["unrestricted_cash"] + c["restricted_cash"]
        out.append(_check("Account 1000 = unrestricted + restricted cash", p, ledger_cash, schedule_cash))
        q = quarter(balances, p)
        schedule_interest = d["cash_interest_paid"] + d["financing_fee_amortization"]
        out.append(_check("Interest expense 7000 for the quarter = cash interest + fee amortization",
                          p, q["7000"], schedule_interest))
    return out


def check_rollforwards(balances, debt, cash):
    """Notes for the reviewer: do the schedules roll forward on their own terms?"""
    out = []
    periods = quarter_ends(balances)
    for prev, p in zip(periods, periods[1:]):
        d0, d1 = debt[prev], debt[p]
        # Unamortized fees should fall by the fee amortization booked in the quarter.
        out.append(_check("Unamortized fees fall by the quarter's fee amortization", p,
                          d0["unamortized_financing_fees"] - d1["financing_fee_amortization"],
                          d1["unamortized_financing_fees"], required=False))
        # The term loan should fall by its scheduled principal payment.
        out.append(_check("Term loan falls by scheduled principal paid", p,
                          d0["term_loan_principal"] - d1["scheduled_principal_paid"],
                          d1["term_loan_principal"], required=False))
        # Capex "financed by finance leases" should add to the finance lease
        # balance. In every quarter without any, the balance falls by 100K,
        # so we use that as the normal paydown.
        paydown = 100_000.0
        out.append(_check("Finance leases = last quarter + lease-financed capex - 100K paydown", p,
                          d0["finance_lease_liabilities"] + cash[p]["capex_financed"] - paydown,
                          d1["finance_lease_liabilities"], required=False))
    for p in periods:
        # data/README.md says finance leases sit in account 2700. That account
        # should then hold at least that much as a credit (liability) balance.
        ledger_2700 = -balances[p]["2700"]
        leases = debt[p]["finance_lease_liabilities"]
        c = _check("Account 2700 credit balance is at least the finance leases", p, leases, ledger_2700,
                   required=False)
        c["status"] = "pass" if ledger_2700 >= leases - TOLERANCE else "fail"
        out.append(c)
    return out


def check_retained_earnings_roll(balances):
    """Note for the reviewer: at each new year, retained earnings (3100) should
    go up by last year's net income, because the income statement is closed
    into it. Both are credits, so we compare them as positive numbers."""
    out = []
    periods = quarter_ends(balances)
    for prev, p in zip(periods, periods[1:]):
        if p[:4] == prev[:4]:
            continue  # same year: nothing is closed out
        expected = -balances[prev]["3100"] + net_income(balances[prev])
        out.append(_check(f"Retained earnings at {p} = {prev} balance + {prev[:4]} net income", p,
                          expected, -balances[p]["3100"], required=False))
    return out


def check_adjustments_in_ledger(balances, adjustments):
    """Note for the reviewer: each add-back that names a ledger account should
    be backed by activity of the right sign in that account, over the four
    quarters ending on its date. A cost added back needs at least that much
    debit; a gain deducted (negative amount) needs at least that much credit."""
    out = []
    for adj in adjustments:
        if adj["ledger_account"] == "n/a":
            continue
        activity = test_period(balances, adj["period_end"])[adj["ledger_account"]]  # debit positive
        c = _check(f"{adj['adjustment_id']} ({adj['description']}) is backed by account "
                   f"{adj['ledger_account']}", adj["period_end"], adj["amount"], activity, required=False)
        if adj["amount"] >= 0:
            c["status"] = "pass" if activity >= adj["amount"] - TOLERANCE else "fail"
        else:
            c["status"] = "pass" if activity <= adj["amount"] + TOLERANCE else "fail"
        out.append(c)
    return out


def run_all(balances=None, debt=None, cash=None, adjustments=None):
    """Every stage 1 check, required ones first."""
    if balances is None:
        balances, _ = load_trial_balances()
    if debt is None:
        debt = load_debt_schedule()
    if cash is None:
        cash = load_cash_and_capex()
    if adjustments is None:
        adjustments = load_adjustments()
    return (check_trial_balances(balances) + check_quarters_add_to_ytd(balances)
            + check_debt_and_cash(balances, debt, cash) + check_rollforwards(balances, debt, cash)
            + check_retained_earnings_roll(balances) + check_adjustments_in_ledger(balances, adjustments))


def to_markdown(checks):
    """The data checks as Markdown tables (the detail part of tieout.md)."""
    required = [c for c in checks if c["required"]]
    notes = [c for c in checks if not c["required"]]
    lines = ["# Stage 1 tie-out", ""]
    failed = [c for c in required if c["status"] == "fail"]
    lines.append(f"Required checks: {len(required) - len(failed)} of {len(required)} pass.")
    lines.append(f"Rollforward notes: {sum(c['status'] == 'pass' for c in notes)} of {len(notes)} pass.")
    for title, rows in (("Required checks", required), ("Rollforward notes for the reviewer", notes)):
        lines += ["", f"## {title}", "",
                  "| Check | Period | Ledger / expected | Schedule / actual | Difference | Status |",
                  "|---|---|---:|---:|---:|---|"]
        for c in rows:
            lines.append(f"| {c['check']} | {c['period']} | {c['expected']:,.2f} | {c['actual']:,.2f} "
                         f"| {c['difference']:,.2f} | {c['status'].upper()} |")
    return "\n".join(lines) + "\n"
