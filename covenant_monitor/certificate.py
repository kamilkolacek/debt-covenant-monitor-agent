"""Stage 5: the compliance certificate draft and the run's tie-out file.

Section 6.01(d) asks for a certificate signed by a Financial Officer that
(a) says no Default has occurred, or describes it, and (b) shows the covenant
calculations in reasonable detail, with a reconciliation of each adjustment
to Consolidated Net Income.

The agent fills in the numbers and stops there. The draft is marked DRAFT,
the no-default statement is a bracketed item for the CFO to confirm, and the
signature block is blank. The agent never signs, dates or sends a certificate.
"""
from datetime import date, timedelta

from . import calc

BORROWER = "Lumina Streaming Co."
AGENT = "Example Agent Bank, N.A., as Administrative Agent"
AGREEMENT = "Senior Secured Credit Agreement dated as of January 15, 2025"


def due_date(test_date):
    """45 days after a quarter-end, 90 days after the fiscal year-end (Section 6.01(d))."""
    d = date.fromisoformat(test_date)
    return (d + timedelta(days=90 if test_date.endswith("12-31") else 45)).isoformat()


def money(x):
    """$1,234.56, or ($800,000.00) for a negative amount, as accountants write it."""
    return f"${x:,.2f}" if x >= 0 else f"(${-x:,.2f})"


def ratio(x):
    return f"{x:.2f} to 1.00"


def certificate_markdown(figures, results, queue):
    """compliance_certificate_draft.md for one test date."""
    f, e = figures, figures["ebitda"]
    test_date = e["test_date"]
    by_id = {r["covenant_id"]: r for r in results}
    open_items = len(queue)

    L = ["# DRAFT: NOT FOR DELIVERY", "",
         "**Compliance Certificate (draft prepared by debt-covenant-monitor for review)**", "",
         f"- **To:** {AGENT}",
         f"- **Borrower:** {BORROWER}",
         f"- **Agreement:** {AGREEMENT} (Section 6.01(d))",
         f"- **Test date:** fiscal quarter ended {test_date}",
         f"- **Due:** {due_date(test_date)}", "",
         f"> This draft stays DRAFT until the {open_items} item(s) in review_queue.csv are cleared, the CFO",
         "> confirms the statement in Part 1, and a Financial Officer signs. The agent does not sign or send it.",
         "", "## Part 1. Defaults", "",
         "[CFO TO CONFIRM: The undersigned certifies that no Default has occurred and is continuing. "
         "If one has, describe it and the action taken.]",
         "", "## Part 2. Financial covenants (Section 7.11)", "",
         "| Covenant | Section | Actual | Required | In compliance |", "|---|---|---:|---:|---|"]
    for r in results:
        if r["covenant_id"] == "CAPEX":
            continue  # tested at the fiscal year-end; shown in Schedule 5 for information
        money_row = r["covenant_id"] == "LIQ"
        actual = money(r["actual"]) if money_row else ratio(r["actual"])
        word = "not more than" if r["comparator"] == "max" else "not less than"
        required = f"{word} {money(r['limit']) if money_row else ratio(r['limit'])}"
        L.append(f"| {r['name']} | {r['section']} | {actual} | {required} | "
                 f"{'Yes' if r['status'] != 'breach' else 'No'} |")

    lev, icr, fccr, liq = by_id["LEV"], by_id["ICR"], by_id["FCCR"], by_id["LIQ"]
    L += ["", "## Schedule 1. Total net leverage (7.11(a))", "",
          "| Line | Amount |", "|---|---:|",
          f"| Term loan, revolver and finance lease principal | {money(f['gross_debt'])} |",
          f"| Less Unrestricted Cash (capped at {money(calc.UNRESTRICTED_CASH_CAP)}) | ({money(f['cash_netted'])}) |",
          f"| **Consolidated Total Net Debt** | **{money(f['net_debt'])}** |",
          f"| Consolidated Adjusted EBITDA (Schedule 6) | {money(f['adjusted_ebitda'])} |",
          f"| **Total Net Leverage Ratio** | **{ratio(lev['actual'])}** |",
          "", "## Schedule 2. Interest coverage (7.11(b))", "",
          "| Line | Amount |", "|---|---:|",
          f"| Consolidated Adjusted EBITDA | {money(f['adjusted_ebitda'])} |",
          f"| Consolidated Cash Interest Expense (excludes fee amortization) | {money(f['cash_interest'])} |",
          f"| **Interest Coverage Ratio** | **{ratio(icr['actual'])}** |",
          "", "## Schedule 3. Fixed charge coverage (7.11(c))", "",
          "| Line | Amount |", "|---|---:|",
          f"| Consolidated Adjusted EBITDA | {money(f['adjusted_ebitda'])} |",
          f"| Less Capital Expenditures not financed with Indebtedness | ({money(f['unfinanced_capex'])}) |",
          f"| Less income taxes paid in cash | ({money(f['cash_taxes'])}) |",
          f"| Less Restricted Payments made in cash | ({money(f['restricted_payments'])}) |",
          f"| **Numerator** | **{money(f['fccr_numerator'])}** |",
          f"| Fixed Charges (cash interest plus scheduled principal) | {money(f['fixed_charges'])} |",
          f"| **Fixed Charge Coverage Ratio** | **{ratio(fccr['actual'])}** |",
          "", "## Schedule 4. Liquidity (7.11(d))", "",
          f"Unrestricted Cash plus unused Revolving Commitments: **{money(liq['actual'])}**."]
    if "CAPEX" in by_id:
        c = by_id["CAPEX"]
        L += ["", "## Schedule 5. Capital expenditures (7.11(e)), for information", "",
              f"Tested at the fiscal year-end against a limit of {money(c['limit'])} "
              f"(including the 50% carry-forward). {c['note']}: {money(c['actual'])}."]
    L += ["", "## Schedule 6. Reconciliation of each adjustment to Consolidated Net Income", "",
          "| Line | Clause | Amount |", "|---|---|---:|"]
    for name, clause, amount in e["reported_lines"]:
        L.append(f"| {name} | {clause or ''} | {money(amount)} |")
    for it in e["items"]:
        if it["counted"]:
            L.append(f"| {it['adjustment_id']} {calc._md(it['description'])} | {it['clause']} | {money(it['counted'])} |")
    if e["buckets"]["transaction"] > e["transaction_allowed"]:
        L.append(f"| Clause (g) cap | (g) | ({money(e['buckets']['transaction'] - e['transaction_allowed'])}) |")
    if e["buckets"]["capped"] > e["h_allowed"]:
        L.append(f"| Clause (h) cap, 10% of {money(e['before_h'])} | (h) | ({money(e['buckets']['capped'] - e['h_allowed'])}) |")
    L += [f"| **Consolidated Adjusted EBITDA** | | **{money(e['adjusted'])}** |", "",
          "Proposed add-backs not included: "
          + (", ".join(f"{it['adjustment_id']} ({it['call']})" for it in e["items"] if not it["counted"]) or "none") + ".",
          "", "## Signature", "",
          "Financial Officer of the Borrower", "",
          "Name: ______________________________", "",
          "Title: ______________________________", "",
          "Signature: ______________________________", "",
          "Date: ______________________________", ""]
    return "\n".join(L)


def tieout_markdown(checks, terms_problems, figures, results, certificate_text, calls, adjustments, queue):
    """tieout.md: every check of the run, each marked PASS or FAIL, then the
    data checks and reviewer notes in detail."""
    from .tieout import to_markdown
    e = figures["ebitda"]

    def line(ok, text):
        return f"| {'PASS' if ok else 'FAIL'} | {text} |"

    required = [c for c in checks if c["required"]]
    foot = round(e["reported"] + e["buckets"]["non_cash"] + e["buckets"]["gain"] + e["transaction_allowed"]
                 + e["buckets"]["pro_forma"] + e["h_allowed"], 2)
    numbers_in_cert = all(
        (money(r["actual"]) if r["covenant_id"] in ("LIQ", "CAPEX") else ratio(r["actual"])) in certificate_text
        for r in results)
    missing = [a["adjustment_id"] for a in adjustments if a["adjustment_id"] not in calls]
    rows = [
        line(not terms_problems, "covenant_terms.csv matches the credit agreement (limits, step-downs, caps)"),
        line(all(c["status"] == "pass" for c in required),
             f"Data ties out: {sum(c['status'] == 'pass' for c in required)} of {len(required)} required checks"),
        line(not missing, "Every proposed add-back has an approved call"
             + (f" (missing: {', '.join(missing)})" if missing else "")),
        line(foot == e["adjusted"], f"EBITDA bridge foots to Adjusted EBITDA {e['adjusted']:,.2f}"),
        line(numbers_in_cert, "Every covenant result in covenant_results.csv appears in the certificate draft"),
        line("DRAFT" in certificate_text.splitlines()[0] and "Signature: ______" in certificate_text,
             "Certificate is marked DRAFT and its signature block is blank"),
    ]
    head = ["# Tie-out", "", f"Test date {e['test_date']}. Review queue: {len(queue)} open item(s).", "",
            "| Status | Check |", "|---|---|"] + rows + [""]
    body = to_markdown(checks).replace("\n## ", "\n### ").replace("# Stage 1 tie-out", "## Data checks", 1)
    return "\n".join(head) + "\n" + body
