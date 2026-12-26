"""Stage 4: roll the Test Period forward through the forecast, and size the fix.

A covenant that passes today can fail next quarter, especially when a limit
steps down (leverage goes from 3.50x to 3.25x on Jun 30, 2027). So for each
forecast scenario we move the four-quarter Test Period forward one quarter at
a time. The first forecast Test Period is three actual quarters plus one
forecast quarter; the fourth is all forecast.

Each quarter is one record with the pieces the covenants need:

    reported EBITDA for the quarter, the approved add-backs booked in it
    (by clause), cash interest, scheduled principal, unfinanced capex, cash
    taxes and restricted payments

Balances (debt, cash, revolver) come from the quarter-end itself.

For a breach we size two fixes:
    equity cure  - the EBITDA needed to comply. Section 7.12: it counts for
                   leverage and fixed charge coverage only, never reduces
                   debt, and stays in the next three Test Periods too.
    debt paydown - how much less net debt would fix leverage instead.
Each scenario is sized on its own path: a cure in one quarter is carried into
the next, and the next quarter's figure is only what is still missing.
"""
import csv
from pathlib import Path

from . import calc
from .calc import headroom, reported_ebitda_lines, status
from .data import quarter, quarter_ends
from .safe_csv import safe_row
from .terms import term_on

CURE_COVENANTS = ("LEV", "FCCR")   # Section 7.12
MAX_CURES_IN_FOUR_QUARTERS = 2


def actual_quarter_record(balances, debt, cash, adjustments, calls, period_end):
    """One actual quarter: reported EBITDA from the ledger, the approved
    add-backs dated in it, and the cash flows from the schedules.
    Pro forma amounts are left out here: they belong to one Test Period, not
    to a quarter, and are added for the window they were approved for."""
    _, reported = reported_ebitda_lines(quarter(balances, period_end))
    rec = {"period_end": period_end, "actual": True, "reported": reported,
           "non_cash": 0.0, "gain": 0.0, "transaction": 0.0, "capped": 0.0,
           "cash_interest": debt[period_end]["cash_interest_paid"],
           "principal": debt[period_end]["scheduled_principal_paid"],
           "capex_unfinanced": cash[period_end]["capex_total"] - cash[period_end]["capex_financed"],
           "cash_taxes": cash[period_end]["cash_taxes_paid"],
           "restricted_payments": cash[period_end]["restricted_payments"]}
    for adj in adjustments:
        call = calls.get(adj["adjustment_id"])
        if adj["period_end"] != period_end or call is None or call["right_call"] != "allow":
            continue
        if call["bucket"] != "pro_forma":
            rec[call["bucket"]] += adj["amount"]
    return rec


def forecast_quarter_record(row):
    """One forecast quarter, as the planning model exported it. Its expected
    add-backs fall in the capped clause (h) bucket (data/README.md)."""
    return {"period_end": row["period_end"], "actual": False, "reported": row["reported_ebitda"],
            "non_cash": 0.0, "gain": 0.0, "transaction": 0.0, "capped": row["expected_addbacks"],
            "cash_interest": row["cash_interest"], "principal": row["scheduled_principal"],
            "capex_unfinanced": row["capex_unfinanced"], "cash_taxes": row["cash_taxes"],
            "restricted_payments": row["restricted_payments"]}


def window_ebitda(records, pro_forma):
    """Consolidated Adjusted EBITDA for four quarter records, in the
    agreement's order, with both caps (same steps as calc.adjusted_ebitda)."""
    total = lambda key: sum(r[key] for r in records)
    before_h = (total("reported") + total("non_cash") + total("gain")
                + min(total("transaction"), calc.TRANSACTION_COST_CAP) + pro_forma)
    return round(before_h + min(total("capped"), calc.CLAUSE_H_CAP_PCT * before_h), 2)


def roll_forward(balances, debt, cash, adjustments, calls, forecast, terms, test_date, scenario):
    """Covenant results for each forecast quarter of one scenario.

    Returns one dict per quarter with the figures, each covenant's result,
    and the cure and paydown still needed on that quarter."""
    if test_date != quarter_ends(balances)[-1]:
        raise ValueError(f"The forecast starts after the last actual quarter ({quarter_ends(balances)[-1]}); "
                         f"{test_date} isn't it")
    actual = [actual_quarter_record(balances, debt, cash, adjustments, calls, p)
              for p in quarter_ends(balances)[-3:]]
    rows = sorted((r for r in forecast if r["scenario"] == scenario and r["period_end"] > test_date),
                  key=lambda r: r["period_end"])
    records = actual + [forecast_quarter_record(r) for r in rows]

    out, cures, paid_down = [], [], 0.0
    for k, row in enumerate(rows):
        window = records[k:k + 4]              # four quarters ending on this forecast quarter
        q = row["period_end"]
        ebitda = window_ebitda(window, row["pro_forma_acquired_ebitda"])
        net_debt = round(row["term_loan_principal"] + row["revolver_drawn"] + row["finance_lease_liabilities"]
                         - min(row["unrestricted_cash"], calc.UNRESTRICTED_CASH_CAP), 2)
        cash_interest = sum(r["cash_interest"] for r in window)
        fixed = cash_interest + sum(r["principal"] for r in window)
        fccr_spend = sum(r["capex_unfinanced"] + r["cash_taxes"] + r["restricted_payments"] for r in window)
        # The forecast has no revolver commitment column; it stays as on the test date.
        commitment = debt[test_date]["revolver_commitment"]
        liquidity = row["unrestricted_cash"] + commitment - row["revolver_drawn"] - row["letters_of_credit"]
        limits = {c: term_on(terms, c, q)["threshold"] for c in ("LEV", "ICR", "FCCR", "LIQ")}
        actuals = {"LEV": net_debt / ebitda, "ICR": ebitda / cash_interest,
                   "FCCR": (ebitda - fccr_spend) / fixed, "LIQ": liquidity}

        # Cures from the three quarters before still count in this Test Period.
        cure_in_force = sum(amount for i, amount in cures if k - i <= 3)
        needed = max(0.0,
                     net_debt / limits["LEV"] - (ebitda + cure_in_force),
                     limits["FCCR"] * fixed - (ebitda + cure_in_force - fccr_spend))
        cure_now = round(needed, 2)
        if cure_now > 0:
            cures.append((k, cure_now))
        paydown_now = round(max(0.0, (net_debt - paid_down) - limits["LEV"] * ebitda), 2)
        paid_down += paydown_now

        results = {}
        for c in ("LEV", "ICR", "FCCR", "LIQ"):
            comparator = term_on(terms, c, q)["comparator"]
            room = headroom(actuals[c], limits[c], comparator)
            results[c] = {"actual": actuals[c], "limit": limits[c], "comparator": comparator,
                          "status": status(room), "headroom_pct": room * 100}
        recent = [i for i, _ in cures if k - i <= 3]
        out.append({"scenario": scenario, "period_end": q, "adj_ebitda_ltm": ebitda, "net_debt": net_debt,
                    "results": results, "cure_needed": cure_now, "paydown_needed": paydown_now,
                    "too_many_cures": len(recent) > MAX_CURES_IN_FOUR_QUARTERS})
    return out


def step_downs_soon(terms, test_date, quarters_ahead=2):
    """Limits that change within the next quarters_ahead quarter-ends after test_date.
    Returns [(covenant_id, date, old limit, new limit)]."""
    last_day = {3: 31, 6: 30, 9: 30, 12: 31}
    ends, (y, m) = [], (int(test_date[:4]), int(test_date[5:7]))
    for _ in range(quarters_ahead):
        m += 3
        if m > 12:
            y, m = y + 1, m - 12
        ends.append(f"{y}-{m:02d}-{last_day[m]}")
    found = []
    for c in sorted({r["covenant_id"] for r in terms if r["test_frequency"] == "quarterly"}):
        now = term_on(terms, c, test_date)["threshold"]
        for d in ends:
            later = term_on(terms, c, d)["threshold"]
            if later != now:
                found.append((c, d, now, later))
                break
    return found


# ---------------------------------------------------------------- output

FORECAST_COLUMNS = ["scenario", "period_end", "covenant_id", "actual", "limit", "comparator", "status",
                    "headroom_pct", "adj_ebitda_ltm", "net_debt", "cure_needed", "paydown_needed",
                    "first_at_risk", "note"]


def forecast_rows(paths):
    """Flatten roll_forward results (one list per scenario) into CSV rows."""
    rows = []
    for path in paths:
        first_breach = next((p["period_end"] for p in path
                             if any(r["status"] == "breach" for r in p["results"].values())), None)
        for p in path:
            for c, r in p["results"].items():
                money = c == "LIQ"
                note = ""
                if c in CURE_COVENANTS and p["cure_needed"] and r["status"] == "breach":
                    note = "cure counts here and in the next three Test Periods; it can't reduce debt"
                if p["too_many_cures"]:
                    note = (note + "; " if note else "") + "more than two cures in four quarters: not allowed"
                rows.append({
                    "scenario": p["scenario"], "period_end": p["period_end"], "covenant_id": c,
                    "actual": f"{r['actual']:.2f}" if money else f"{r['actual']:.4f}",
                    "limit": f"{r['limit']:.2f}", "comparator": r["comparator"], "status": r["status"],
                    "headroom_pct": f"{r['headroom_pct']:.1f}",
                    "adj_ebitda_ltm": f"{p['adj_ebitda_ltm']:.2f}", "net_debt": f"{p['net_debt']:.2f}",
                    "cure_needed": f"{p['cure_needed']:.2f}" if c in CURE_COVENANTS else "",
                    "paydown_needed": f"{p['paydown_needed']:.2f}" if c == "LEV" else "",
                    "first_at_risk": "yes" if p["period_end"] == first_breach and r["status"] == "breach" else "",
                    "note": note})
    return rows


def write_forecast(paths, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FORECAST_COLUMNS)
        w.writeheader()
        for r in forecast_rows(paths):
            w.writerow(safe_row(r))


def forecast_flags(paths, steps):
    """Review queue items from the forecast: TIGHT, FORECAST_BREACH,
    CURE_NEEDED and STEP_DOWN_SOON, in the review queue's own shape."""
    items = []

    def add(flag, item, detail, dollars, action):
        items.append({"flag": flag, "item": item, "detail": detail,
                      "dollar_effect": round(abs(dollars), 2), "action_needed": action})

    for path in paths:
        scenario = path[0]["scenario"]
        for c in ("LEV", "ICR", "FCCR", "LIQ"):
            breaches = [p for p in path if p["results"][c]["status"] == "breach"]
            tight = [p for p in path if p["results"][c]["status"] == "tight"]
            if breaches:
                first = breaches[0]
                r = first["results"][c]
                add("FORECAST_BREACH", f"{scenario} {c}",
                    f"{c} {r['actual']:.2f} against {r['limit']:.2f} at {first['period_end']}, "
                    f"{len(breaches)} quarter(s) in breach", first["cure_needed"] or first["paydown_needed"],
                    "Plan the fix with the CFO before the quarter closes")
            if tight:
                low = min(tight, key=lambda p: p["results"][c]["headroom_pct"])
                money = c == "LIQ"
                v = low["results"][c]
                shown = f"{v['actual']:,.0f}" if money else f"{v['actual']:.2f}"
                add("TIGHT", f"{scenario} {c}",
                    f"Forecast headroom under 10% in {len(tight)} quarter(s); lowest {v['headroom_pct']:.1f}% "
                    f"({shown}) at {low['period_end']}", 0, "Watch it; tell the CFO")
        cures = [p for p in path if p["cure_needed"]]
        if cures:
            sizes = ", ".join(f"{p['cure_needed']:,.0f} at {p['period_end']}" for p in cures)
            pays = ", ".join(f"{p['paydown_needed']:,.0f} at {p['period_end']}" for p in path if p["paydown_needed"])
            add("CURE_NEEDED", f"{scenario}",
                f"Equity cure {sizes}; or debt paydown {pays}",
                sum(p["cure_needed"] for p in cures),
                "The cure decision and timing are the board's and the CFO's")
    for c, d, old, new in steps:
        add("STEP_DOWN_SOON", c, f"Limit changes from {old:.2f} to {new:.2f} on {d}", 0,
            "Check the forecast against the new limit")
    return items
