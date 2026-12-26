"""Stage 2: the covenant math, in the order the credit agreement defines it.

Everything follows data/credit_agreement_excerpt.md, not GAAP. Read this file
next to Section 1.01 and Section 7.11 of the agreement.

    Consolidated Adjusted EBITDA (Section 1.01), for the four quarters:
        net income
      + (a) interest expense   (b) income tax   (d) D&A   (e) stock comp
      = reported EBITDA
      + (e) other non-cash charges (impairments, write-downs)
      + (f) minus non-recurring gains
      + (g) acquisition costs, capped at $2,500,000 per Test Period
      + pro forma EBITDA of a business bought during the Test Period
      = subtotal before clause (h)
      + (h) restructuring, severance, integration and synergies,
            capped at 10% of that subtotal
      = Consolidated Adjusted EBITDA

    Consolidated Total Net Debt, on the test date:
        term loan + revolver drawn + finance leases (principal, from the debt
        schedule, never account 2600) - unrestricted cash up to $25,000,000

Which add-backs are allowed, and under which clause, is a judgment call.
Claude Code proposes the calls (/addback-review) and a person approves them
(review.py). calc.py uses only approved calls: an add-back with no approved
call counts for nothing.
"""
import csv
from pathlib import Path

from .data import (DATA_DIR, load_forecast, net_income, read_csv, sum_flows, test_period,
                   test_period_end_dates)
from .safe_csv import safe_row
from .terms import capex_limit, term_on

# Caps written into the agreement (a test checks each against its text).
TRANSACTION_COST_CAP = 2_500_000.0     # clause (g), per Test Period
CLAUSE_H_CAP_PCT = 0.10                # clause (h), share of EBITDA before clause (h)
UNRESTRICTED_CASH_CAP = 25_000_000.0   # most cash that nets against debt
TIGHT_BELOW = 0.10                     # headroom under 10% is flagged "tight"

# The bucket names in the add-back calls, and the clause each one rests on.
CLAUSES = {
    "non_cash": "(e) non-cash charge",
    "gain": "(f) non-recurring gain, deducted",
    "transaction": "(g) acquisition costs, $2.5M cap",
    "pro_forma": "Pro Forma Basis",
    "capped": "(h) restructuring and synergies, 10% cap",
}


def load_answer_key_calls(path=DATA_DIR / "answer_key_adjustments.csv"):
    """The answer key's calls, {adjustment_id: {"right_call", "bucket", "reason"}}.
    FOR SCORING AND TESTS ONLY. The agent itself runs on approved calls."""
    return {r["adjustment_id"]: r for r in read_csv(path)}


# ---------------------------------------------------------------- EBITDA

def reported_ebitda_lines(income_statement):
    """Net income and the four lines added back to reach reported EBITDA.
    Account 6700 holds depreciation and intangible amortization only;
    content amortization sits in 5000 and stays in, as clause (d) says."""
    a = income_statement
    lines = [
        ("Net income", None, net_income(a)),
        ("Interest expense (7000)", "(a)", a["7000"]),
        ("Income tax expense (8000)", "(b)", a["8000"]),
        ("Depreciation and amortization (6700)", "(d)", a["6700"]),
        ("Stock-based compensation (6100)", "(e)", a["6100"]),
    ]
    total = round(sum(amount for _, _, amount in lines), 2)
    return lines, total


def adjusted_ebitda(balances, test_date, adjustments, calls):
    """Build Consolidated Adjusted EBITDA for the Test Period ending test_date.

    Returns a dict with every step, so the bridge file can show each line.
    An add-back counts when its date falls inside the Test Period. A pro forma
    amount counts only for the Test Period ending on its own date, because it
    is the acquired company's EBITDA for the part of THAT period before the
    deal closed; an earlier or later period would need its own figure.
    """
    window = test_period_end_dates(balances, test_date)
    lines, reported = reported_ebitda_lines(test_period(balances, test_date))

    items, buckets = [], {b: 0.0 for b in CLAUSES}
    for adj in adjustments:
        call = calls.get(adj["adjustment_id"])
        if call is None:  # not approved yet: it counts for nothing
            call = {"right_call": "not approved", "bucket": None, "reason": "No approved call yet"}
        bucket = call["bucket"] if call["right_call"] == "allow" else None
        if bucket == "pro_forma":
            in_period = adj["period_end"] == test_date
        else:
            in_period = adj["period_end"] in window
        counted = adj["amount"] if (bucket and in_period) else 0.0
        if counted:
            buckets[bucket] += counted
        items.append({**adj, "call": call["right_call"], "bucket": bucket,
                      "clause": CLAUSES.get(bucket, "none"), "reason": call["reason"],
                      "in_period": in_period, "counted": counted})

    transaction_allowed = min(buckets["transaction"], TRANSACTION_COST_CAP)
    before_h = round(reported + buckets["non_cash"] + buckets["gain"]
                     + transaction_allowed + buckets["pro_forma"], 2)
    h_cap = round(CLAUSE_H_CAP_PCT * before_h, 2)
    h_allowed = round(min(buckets["capped"], h_cap), 2)
    return {
        "test_date": test_date, "window": window,
        "reported_lines": lines, "reported": reported,
        "items": items, "buckets": {k: round(v, 2) for k, v in buckets.items()},
        "transaction_allowed": round(transaction_allowed, 2),
        "before_h": before_h, "h_cap": h_cap, "h_allowed": h_allowed,
        "adjusted": round(before_h + h_allowed, 2),
    }


# ---------------------------------------------------------------- the other figures

def covenant_figures(balances, debt, cash, test_date, adjustments, calls):
    """Every number the four quarterly covenants need, for one test date."""
    e = adjusted_ebitda(balances, test_date, adjustments, calls)
    window = e["window"]
    d, c = debt[test_date], cash[test_date]

    gross_debt = d["term_loan_principal"] + d["revolver_drawn"] + d["finance_lease_liabilities"]
    cash_netted = min(c["unrestricted_cash"], UNRESTRICTED_CASH_CAP)
    flows = sum_flows(debt, ["cash_interest_paid", "scheduled_principal_paid"], window)
    spend = sum_flows(cash, ["capex_total", "capex_financed", "cash_taxes_paid", "restricted_payments"], window)
    unfinanced_capex = spend["capex_total"] - spend["capex_financed"]
    fccr_numerator = (e["adjusted"] - unfinanced_capex - spend["cash_taxes_paid"]
                      - spend["restricted_payments"])
    revolver_available = d["revolver_commitment"] - d["revolver_drawn"] - d["letters_of_credit"]

    return {
        "ebitda": e,
        "adjusted_ebitda": e["adjusted"],
        # Undrawn letters of credit are not debt. The sample's letters of credit
        # are all undrawn, so they only reduce what the revolver can still lend.
        "gross_debt": round(gross_debt, 2),
        "cash_netted": round(cash_netted, 2),
        "net_debt": round(gross_debt - cash_netted, 2),
        "cash_interest": flows["cash_interest_paid"],  # excludes fee amortization
        "fixed_charges": round(flows["cash_interest_paid"] + flows["scheduled_principal_paid"], 2),
        "unfinanced_capex": round(unfinanced_capex, 2),
        "cash_taxes": spend["cash_taxes_paid"],
        "restricted_payments": spend["restricted_payments"],
        "fccr_numerator": round(fccr_numerator, 2),
        "liquidity": round(c["unrestricted_cash"] + revolver_available, 2),
    }


def fiscal_year_capex(cash, test_date, forecast=None, scenario="base"):
    """Capital expenditures for the fiscal year of test_date: the quarters
    spent so far plus the rest of the year from the forecast. Capex financed
    by leases counts too (Section 1.01). The forecast gives only unfinanced
    capex, so the projection assumes no new lease-financed capex."""
    year = test_date[:4]
    spent = sum(r["capex_total"] for p, r in cash.items() if p[:4] == year and p <= test_date)
    if forecast is None:
        forecast = load_forecast()
    planned = sum(r["capex_unfinanced"] for r in forecast
                  if r["scenario"] == scenario and r["period_end"][:4] == year and r["period_end"] > test_date)
    prior = sum(r["capex_total"] for p, r in cash.items() if p[:4] == str(int(year) - 1))
    return {"fiscal_year": int(year), "spent": round(spent, 2), "planned": round(planned, 2),
            "projected": round(spent + planned, 2), "prior_year": round(prior, 2)}


# ---------------------------------------------------------------- pass, tight or breach

def headroom(actual, limit, comparator):
    """How far the actual can move before it breaks the limit, as a share of
    the limit. Negative means a breach."""
    if comparator == "max":
        return (limit - actual) / limit
    return (actual - limit) / limit


def status(room):
    if room < 0:
        return "breach"
    return "tight" if room < TIGHT_BELOW else "pass"


def test_covenants(figures, terms, test_date, capex=None):
    """One result row per covenant for test_date, with the dollar cushion:
    how far EBITDA (or liquidity, or capex) can move before a breach."""
    f = figures
    ebitda = f["adjusted_ebitda"]
    rows = []

    def add(covenant_id, actual, limit, cushion, means, note=""):
        t = term_on(terms, covenant_id, test_date if covenant_id != "CAPEX" else f"{capex['fiscal_year']}-12-31")
        room = headroom(actual, limit, t["comparator"])
        rows.append({"test_date": test_date, "covenant_id": covenant_id, "name": t["name"],
                     "section": t["section"], "actual": actual, "limit": limit,
                     "comparator": t["comparator"], "status": status(room), "headroom_pct": room * 100,
                     "cushion": round(cushion, 2), "cushion_means": means, "note": note})

    lev_max = term_on(terms, "LEV", test_date)["threshold"]
    lev = f["net_debt"] / ebitda
    ebitda_room = ebitda - f["net_debt"] / lev_max
    debt_room = lev_max * ebitda - f["net_debt"]
    add("LEV", lev, lev_max, ebitda_room,
        f"Adjusted EBITDA can fall {ebitda_room:,.0f}, or net debt can rise {debt_room:,.0f}, before a breach")

    icr_min = term_on(terms, "ICR", test_date)["threshold"]
    icr_room = ebitda - icr_min * f["cash_interest"]
    add("ICR", ebitda / f["cash_interest"], icr_min, icr_room,
        f"Adjusted EBITDA can fall {icr_room:,.0f} before a breach")

    fccr_min = term_on(terms, "FCCR", test_date)["threshold"]
    fccr_room = f["fccr_numerator"] - fccr_min * f["fixed_charges"]
    add("FCCR", f["fccr_numerator"] / f["fixed_charges"], fccr_min, fccr_room,
        f"Adjusted EBITDA can fall {fccr_room:,.0f} before a breach")

    liq_min = term_on(terms, "LIQ", test_date)["threshold"]
    add("LIQ", f["liquidity"], liq_min, f["liquidity"] - liq_min,
        f"Liquidity can fall {f['liquidity'] - liq_min:,.0f} before a breach")

    if capex is not None:
        limit = capex_limit(terms, capex["fiscal_year"], capex["prior_year"])
        add("CAPEX", capex["projected"], limit, limit - capex["projected"],
            f"Capex can rise {limit - capex['projected']:,.0f} for the year before a breach",
            note=f"FY{capex['fiscal_year']} projected: {capex['spent']:,.0f} spent to {test_date} "
                 f"+ {capex['planned']:,.0f} base forecast")
    return rows


# ---------------------------------------------------------------- output files

RESULT_COLUMNS = ["test_date", "covenant_id", "name", "section", "actual", "limit", "comparator",
                  "status", "headroom_pct", "cushion", "cushion_means", "note"]


def write_results(rows, path):
    """covenant_results.csv: ratios to 4 decimals, dollars to cents, headroom to 0.1%."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RESULT_COLUMNS)
        w.writeheader()
        for r in rows:
            money = r["covenant_id"] in ("LIQ", "CAPEX")
            out = {**r,
                   "actual": f"{r['actual']:.2f}" if money else f"{r['actual']:.4f}",
                   "limit": f"{r['limit']:.2f}",
                   "headroom_pct": f"{r['headroom_pct']:.1f}",
                   "cushion": f"{r['cushion']:.2f}"}
            w.writerow(safe_row(out))


def _md(text):
    """Keep text from a source file from breaking a Markdown table."""
    return str(text).replace("|", "/").replace("\n", " ")


def bridge_markdown(figures, calls_source="data/approved_adjustments.csv"):
    """ebitda_bridge.md: net income to Consolidated Adjusted EBITDA, line by line."""
    e = figures["ebitda"]
    first, last = e["window"][0], e["window"][-1]
    L = [f"# EBITDA bridge, Test Period ending {e['test_date']}", "",
         f"Four quarters ending {first} to {last}. Amounts in USD. Add-back calls: {calls_source}.", "",
         "## Net income to reported EBITDA", "",
         "| Line | Clause | Amount |", "|---|---|---:|"]
    for name, clause, amount in e["reported_lines"]:
        L.append(f"| {name} | {clause or ''} | {amount:,.2f} |")
    L += [f"| **Reported EBITDA** | | **{e['reported']:,.2f}** |", "",
          "## Add-backs", "",
          "| ID | Description | Proposed | Call | Clause | Counted | Note |",
          "|---|---|---:|---|---|---:|---|"]
    for it in e["items"]:
        if it["call"] == "not approved":
            note = "no approved call yet, counts for nothing"
        elif it["call"] != "allow":
            note = "rejected: " + it["reason"]
        elif not it["in_period"]:
            note = "outside this Test Period"
        else:
            note = it["reason"]
        L.append(f"| {it['adjustment_id']} | {_md(it['description'])} | {it['amount']:,.2f} | {it['call']} "
                 f"| {it['clause']} | {it['counted']:,.2f} | {_md(note)} |")
    b = e["buckets"]
    L += ["", "## From reported to Adjusted EBITDA", "",
          "| Step | Amount |", "|---|---:|",
          f"| Reported EBITDA | {e['reported']:,.2f} |",
          f"| (e) other non-cash charges | {b['non_cash']:,.2f} |",
          f"| (f) non-recurring gains deducted | {b['gain']:,.2f} |",
          f"| (g) acquisition costs ({b['transaction']:,.2f} proposed, cap {TRANSACTION_COST_CAP:,.0f}) "
          f"| {e['transaction_allowed']:,.2f} |",
          f"| Pro forma EBITDA of acquired businesses | {b['pro_forma']:,.2f} |",
          f"| **Subtotal before clause (h)** | **{e['before_h']:,.2f}** |",
          f"| (h) bucket: {b['capped']:,.2f} proposed, cap 10% = {e['h_cap']:,.2f} | {e['h_allowed']:,.2f} |",
          f"| **Consolidated Adjusted EBITDA** | **{e['adjusted']:,.2f}** |"]
    trimmed = b["capped"] - e["h_allowed"]
    if trimmed > 0:
        L += ["", f"The 10% cap trims the clause (h) bucket by {trimmed:,.2f}."]
    return "\n".join(L) + "\n"
