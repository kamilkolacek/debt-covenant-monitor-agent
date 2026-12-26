"""Stage 2: the covenant terms, and which limit is in force on a test date.

covenant_terms.csv is the structured copy of Section 7.11 that the code runs
on. A person confirms it against the agreement for every new deal, and a test
checks it against data/credit_agreement_excerpt.md, so a step-down typed wrong
in one place is caught.

One row per covenant per period of the limit. Leverage has three rows because
its maximum steps down: 3.50x to Mar 31, 2027, 3.25x from Jun 30, 2027, and
3.00x from Jun 30, 2028.
"""
from .data import DATA_DIR, read_csv

# Section 7.11(e) gives the fiscal 2025 capex limit in words only:
# "(fiscal 2025 limit: $20,000,000)". From fiscal 2026 the CSV row applies
# ($22,000,000 plus 50% of the prior year's unused amount).
FY2025_CAPEX_LIMIT = 20_000_000.0
CAPEX_CARRY_FORWARD = 0.50


def load_terms(path=DATA_DIR / "covenant_terms.csv"):
    """The covenant rows, with threshold as a number and blank dates as None."""
    rows = read_csv(path)
    for r in rows:
        r["threshold"] = float(r["threshold"])
        r["effective_to"] = r["effective_to"] or None
    return rows


def term_on(terms, covenant_id, test_date):
    """The row for one covenant that is in force on test_date (YYYY-MM-DD).

    A row applies from effective_from to effective_to, both included. A blank
    effective_to means "and after". Dates are compared as text, which works
    because they are all written YYYY-MM-DD.
    """
    found = [r for r in terms
             if r["covenant_id"] == covenant_id
             and r["effective_from"] <= test_date
             and (r["effective_to"] is None or test_date <= r["effective_to"])]
    if len(found) != 1:
        raise ValueError(f"{len(found)} rows of covenant_terms.csv apply to {covenant_id} on {test_date}")
    return found[0]


def limit_on(terms, covenant_id, test_date):
    """The threshold for one covenant on test_date, e.g. limit_on(t, 'LEV', '2027-06-30') = 3.25."""
    return term_on(terms, covenant_id, test_date)["threshold"]


def capex_limit(terms, fiscal_year, prior_year_capex):
    """Section 7.11(e): the fiscal year's capex limit plus 50% of the prior
    year's unused amount. prior_year_capex is what was spent last year.

    FY2026: $22,000,000 + 50% x ($20,000,000 - $16,000,000) = $24,000,000.
    """
    if fiscal_year == 2025:
        return FY2025_CAPEX_LIMIT  # first year: no prior year to carry forward
    base = limit_on(terms, "CAPEX", f"{fiscal_year}-12-31")
    if fiscal_year - 1 == 2025:
        prior_limit = FY2025_CAPEX_LIMIT
    else:
        # A later year would need its own prior-year carry-forward too; the
        # sample data only reaches fiscal 2026, so keep it simple and say so.
        raise ValueError("capex_limit only knows fiscal 2025 and 2026 in this sample")
    unused = max(prior_limit - prior_year_capex, 0.0)
    return base + CAPEX_CARRY_FORWARD * unused


# ---------------------------------------------------------------- check against the agreement

def _iso(words):
    """'March 31, 2025' -> '2025-03-31'."""
    from datetime import datetime
    return datetime.strptime(words, "%B %d, %Y").strftime("%Y-%m-%d")


def _amount(text):
    """'$25,000,000' -> 25000000.0"""
    return float(text.replace("$", "").replace(",", ""))


def _paragraph(agreement, label):
    """The text of one lettered paragraph of Section 7.11, e.g. '(b)'."""
    start = agreement.index(f"**{label}")
    stops = [x for x in (agreement.find("\n**(", start + 1), agreement.find("\n## ", start)) if x != -1]
    return agreement[start:min(stops) if stops else None]


def set_of(terms, column, value):
    """Rows of covenant_terms.csv with column == value, one per covenant."""
    seen, out = set(), []
    for r in terms:
        if r[column] == value and r["covenant_id"] not in seen:
            seen.add(r["covenant_id"])
            out.append(r)
    return out


def check_against_agreement(terms, agreement_text, caps):
    """Compare covenant_terms.csv (and the caps the code uses) with the
    agreement's own words. Returns a list of differences; empty = they agree.

    caps = {"transaction": 2_500_000, "clause_h_pct": 0.10, "cash": 25_000_000}
    Each difference is a plain sentence a controller can act on.
    """
    import re
    a = agreement_text
    problems = []

    def same(what, ours, theirs):
        if ours != theirs:
            problems.append(f"{what}: covenant_terms.csv or the code says {ours}, the agreement says {theirs}")

    # 7.11(a): the leverage table and its step-downs
    table = [(_iso(f), _iso(t), float(x)) for f, t, x in
             re.findall(r"\| (\w+ \d+, \d{4}) through (\w+ \d+, \d{4}) \| ([\d.]+) to 1\.00 \|", a)]
    table += [(_iso(f), None, float(x)) for f, x in
              re.findall(r"\| (\w+ \d+, \d{4}) and after \| ([\d.]+) to 1\.00 \|", a)]
    ours = sorted((r["effective_from"], r["effective_to"], r["threshold"])
                  for r in terms if r["covenant_id"] == "LEV")
    same("Leverage limits and step-down dates", ours, sorted(table))

    # 7.11(b) to (e)
    def found(pattern, label):
        m = re.search(pattern, _paragraph(a, label))
        return m.group(1) if m else None

    icr, fccr = found(r"not less than \*\*([\d.]+) to 1\.00\*\*", "(b)"), found(r"not less than \*\*([\d.]+) to 1\.00\*\*", "(c)")
    liq, capex = found(r"not less than \*\*(\$[\d,]+)\*\*", "(d)"), found(r"not to exceed \*\*(\$[\d,]+)\*\*", "(e)")
    fy25 = found(r"fiscal 2025 limit: (\$[\d,]+)", "(e)")
    same("Minimum interest coverage", limit_on(terms, "ICR", "2025-03-31"), float(icr) if icr else None)
    same("Minimum fixed charge coverage", limit_on(terms, "FCCR", "2025-03-31"), float(fccr) if fccr else None)
    same("Minimum liquidity", limit_on(terms, "LIQ", "2025-03-31"), _amount(liq) if liq else None)
    same("Maximum capex from fiscal 2026", limit_on(terms, "CAPEX", "2026-12-31"), _amount(capex) if capex else None)
    same("Fiscal 2025 capex limit", FY2025_CAPEX_LIMIT, _amount(fy25) if fy25 else None)
    same("Capex carry-forward", "plus 50%" if CAPEX_CARRY_FORWARD == 0.5 else CAPEX_CARRY_FORWARD,
         "plus 50%" if "plus 50%" in _paragraph(a, "(e)") else "not found")

    # Caps in the Section 1.01 definitions
    g = re.search(r"- \(g\).*?not to exceed \*\*(\$[\d,]+)\*\*", a, re.S)
    h = re.search(r"- \(h\).*?shall not exceed \*\*(\d+)%\*\*", a, re.S)
    cash = re.search(r"Unrestricted Cash in an amount not to exceed \*\*(\$[\d,]+)\*\*", a)
    same("Clause (g) acquisition cost cap", caps["transaction"], _amount(g.group(1)) if g else None)
    same("Clause (h) cap", caps["clause_h_pct"], int(h.group(1)) / 100 if h else None)
    same("Unrestricted cash netting cap", caps["cash"], _amount(cash.group(1)) if cash else None)

    # 7.12: the equity cure covers 7.11(a) and (c) only
    curable = sorted(r["covenant_id"] for r in set_of(terms, "curable", "yes"))
    if "fails (or would fail) Section 7.11(a) or (c)" not in a:
        problems.append("Section 7.12: the cure wording for 7.11(a) and (c) was not found")
    same("Covenants the equity cure can fix", curable, ["FCCR", "LEV"])
    return problems
