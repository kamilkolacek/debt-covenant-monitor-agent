"""Stage 1: load the sample data and turn year-to-date figures into quarters.

Everything here returns plain dicts, so you can print them and see exactly
what the agent works with. No covenant math happens in this file.

Three shapes come out of the loaders:

    trial balances   {"2026-09-30": {"1000": 26500000.0, "2600": -199925000.0, ...}, ...}
                     one dict per quarter-end, account_id -> balance
                     (debit minus credit: positive = debit, negative = credit)

    debt schedule    {"2026-09-30": {"term_loan_principal": 182875000.0, ...}, ...}

    cash and capex   {"2026-09-30": {"unrestricted_cash": 22500000.0, ...}, ...}

Why quarters need building: income statement accounts in the trial balance
are year to date. They start again at zero every January. So the quarter to
Sep 30 is the Sep 30 balance minus the Jun 30 balance, and a Test Period
(the four quarters the covenants look at) is four of those added up.
Balance sheet accounts are a point in time, so they are never added up.
"""
import csv
from pathlib import Path

# The data/ folder that ships with the repo.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# On Lumina's standard chart, accounts 4000 and up are the income statement
# (revenue, costs, interest, tax). Accounts below 4000 are the balance sheet.
FIRST_INCOME_STATEMENT_ACCOUNT = 4000

# Columns in debt_schedule.csv and cash_and_capex.csv that are flows for the
# quarter (paid or spent during it). Every other column is a balance on the date.
DEBT_FLOWS = ["cash_interest_paid", "scheduled_principal_paid", "financing_fee_amortization"]
CASH_FLOWS = ["capex_total", "capex_financed", "cash_taxes_paid", "restricted_payments"]


def read_csv(path):
    """Read any CSV file into a list of dicts, one dict per row."""
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def is_income_statement(account_id):
    """True for revenue and expense accounts, which are year to date."""
    return int(account_id) >= FIRST_INCOME_STATEMENT_ACCOUNT


def load_trial_balances(path=DATA_DIR / "trial_balance_lumina_ytd.csv"):
    """Load the consolidated trial balance file.

    Returns (balances, names):
        balances  {period_end: {account_id: debit minus credit}}
        names     {account_id: account_name}
    Stops with an error if an account appears twice in the same quarter.
    """
    balances, names = {}, {}
    for r in read_csv(path):
        period = balances.setdefault(r["period_end"], {})
        if r["account_id"] in period:
            raise ValueError(f"{path}: account {r['account_id']} appears twice at {r['period_end']}")
        period[r["account_id"]] = round(float(r["debit"] or 0) - float(r["credit"] or 0), 2)
        names[r["account_id"]] = r["account_name"]
    return balances, names


def _load_by_period(path):
    """Load a CSV with a period_end column into {period_end: {column: number}}."""
    out = {}
    for r in read_csv(path):
        period_end = r.pop("period_end")
        out[period_end] = {k: float(v) for k, v in r.items()}
    return out


def load_debt_schedule(path=DATA_DIR / "debt_schedule.csv"):
    """Term loan, revolver, letters of credit, finance leases and unamortized
    fees (balances on the date), plus cash interest, scheduled principal and
    fee amortization paid in the quarter."""
    return _load_by_period(path)


def load_cash_and_capex(path=DATA_DIR / "cash_and_capex.csv"):
    """Unrestricted and restricted cash (balances on the date), plus capex,
    the part of capex financed by leases, cash taxes and restricted payments
    in the quarter."""
    return _load_by_period(path)


def load_adjustments(path=DATA_DIR / "ebitda_adjustments_proposed.csv"):
    """Management's proposed EBITDA add-backs, as written. ledger_account is
    'n/a' for items that aren't in the ledger (synergies, pro forma EBITDA).
    Stage 1 only checks them against the ledger; stage 3 judges them."""
    rows = read_csv(path)
    for r in rows:
        r["amount"] = float(r["amount"])
    return rows


def load_forecast(path=DATA_DIR / "forecast_quarterly.csv"):
    """The planning model's forecast: one row per scenario (base, downside)
    and quarter-end, every column but scenario and period_end as a number.
    Stage 2 uses it only for the rest-of-year capex; stage 4 uses the rest."""
    rows = read_csv(path)
    for r in rows:
        for k in r:
            if k not in ("scenario", "period_end"):
                r[k] = float(r[k])
    return rows


def quarter_ends(balances):
    """The quarter-end dates in the data, oldest first, e.g. ['2025-03-31', ...]."""
    return sorted(balances)


def total_balance(accounts):
    """Debits minus credits for one quarter. A trial balance that balances returns 0.00."""
    return round(sum(accounts.values()), 2)


def quarter(balances, period_end):
    """One quarter on its own.

    Income statement accounts: this quarter-end's year-to-date balance minus
    the previous quarter-end's, except in March, when year to date is already
    just the one quarter. Balance sheet accounts: the balance on the date.
    """
    current = balances[period_end]
    periods = quarter_ends(balances)
    i = periods.index(period_end)
    first_quarter_of_year = period_end[5:7] == "03"
    if not first_quarter_of_year and i == 0:
        raise ValueError(f"No earlier quarter in the data to subtract from {period_end}")
    previous = {} if first_quarter_of_year else balances[periods[i - 1]]

    out = {}
    for account, balance in current.items():
        if is_income_statement(account):
            out[account] = round(balance - previous.get(account, 0.0), 2)
        else:
            out[account] = balance
    return out


def test_period_end_dates(balances, period_end):
    """The four quarter-ends that make up the Test Period ending on period_end."""
    periods = quarter_ends(balances)
    i = periods.index(period_end)
    if i < 3:
        raise ValueError(f"The data has fewer than four quarters up to {period_end}")
    return periods[i - 3:i + 1]


def test_period(balances, period_end):
    """Income statement for the Test Period ending on period_end: the four
    quarters added up, account by account. Balance sheet accounts are left out,
    because adding up four balances means nothing."""
    total = {}
    for q in test_period_end_dates(balances, period_end):
        for account, amount in quarter(balances, q).items():
            if is_income_statement(account):
                total[account] = round(total.get(account, 0.0) + amount, 2)
    return total


def net_income(income_statement):
    """Net income from income statement balances. Revenue sits as a credit
    (negative), costs as debits (positive), so net income is minus the sum."""
    return round(-sum(v for k, v in income_statement.items() if is_income_statement(k)), 2)


def sum_flows(by_period, columns, periods):
    """Add up flow columns (like cash interest paid) over a list of quarter-ends."""
    return {c: round(sum(by_period[p][c] for p in periods), 2) for c in columns}
