"""Stage 3: Claude Code's add-back calls, a person's approval, and the review queue.

The flow:

    1. /addback-review (in Claude Code) writes output/claude_calls.csv:
       one row per proposed add-back with a clause (e, f, g, h, pro_forma or
       none), a rating (high, medium, low) and a one-line reason.
    2. A person reads the calls, edits any they disagree with, then runs
           python3 -m covenant_monitor approve output/claude_calls.csv --by "Name" --note "..."
       which copies them into data/approved_adjustments.csv with the
       reviewer's name, the date and the note, and adds a line per item to
       data/approval_log.csv (added to, never rewritten).
    3. calc.py uses ONLY approved calls. An add-back with no approved call
       counts for nothing and goes to the review queue.

Claude never changes an amount, adds an item or drops one: the approve step
checks the calls file against the proposed file and refuses if it does.
"""
import csv
from datetime import datetime
from pathlib import Path

from .data import DATA_DIR, read_csv
from .safe_csv import safe_row

APPROVED_FILE = DATA_DIR / "approved_adjustments.csv"
CLAUDE_COLUMNS = ["adjustment_id", "period_end", "description", "amount", "clause", "rating", "reason"]
APPROVED_COLUMNS = CLAUDE_COLUMNS + ["approved_by", "approved_at", "note"]
LOG_COLUMNS = ["approved_at", "approved_by", "adjustment_id", "previous_clause", "clause", "action", "note"]

# The clause Claude names -> the bucket calc.py adds it to.
CLAUSE_TO_BUCKET = {"e": "non_cash", "f": "gain", "g": "transaction", "h": "capped",
                    "pro_forma": "pro_forma", "none": None}
RATINGS = ("high", "medium", "low")


def check_calls(calls, proposed):
    """Every reason a calls file can't be used, as plain sentences. Empty = fine.

    The calls must cover each proposed add-back exactly once, with the same
    date, description and amount, a known clause and a known rating."""
    problems = []
    by_id = {}
    for c in calls:
        if c["adjustment_id"] in by_id:
            problems.append(f"{c['adjustment_id']} appears more than once")
        by_id[c["adjustment_id"]] = c
    proposed_ids = {p["adjustment_id"] for p in proposed}
    for extra in sorted(set(by_id) - proposed_ids):
        problems.append(f"{extra} is not a proposed add-back (items may not be added)")
    for p in proposed:
        c = by_id.get(p["adjustment_id"])
        if c is None:
            problems.append(f"{p['adjustment_id']} has no call (items may not be dropped)")
            continue
        try:
            same_amount = round(float(c["amount"]), 2) == round(float(p["amount"]), 2)
        except ValueError:
            same_amount = False
        if not same_amount:
            problems.append(f"{p['adjustment_id']}: amount {c['amount']} differs from the proposed "
                            f"{float(p['amount']):.2f} (amounts may not be changed)")
        if c["period_end"] != p["period_end"] or c["description"] != p["description"]:
            problems.append(f"{p['adjustment_id']}: date or description differs from the proposed file")
        if c["clause"] not in CLAUSE_TO_BUCKET:
            problems.append(f"{p['adjustment_id']}: clause '{c['clause']}' is not one of e, f, g, h, pro_forma, none")
        if c["rating"] not in RATINGS:
            problems.append(f"{p['adjustment_id']}: rating '{c['rating']}' is not high, medium or low")
        if not c["reason"].strip():
            problems.append(f"{p['adjustment_id']}: the reason is blank")
    return problems


def _write(path, columns, rows, append=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists() or not append
    with open(path, "a" if append else "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns)
        if new_file:
            w.writeheader()
        for r in rows:
            w.writerow(safe_row({k: r.get(k, "") for k in columns}))


def approve(calls_path, proposed, by, note="", approved_path=APPROVED_FILE, now=None):
    """Copy reviewed calls into approved_adjustments.csv with reviewer, date
    and note, and log each item. Returns the number of calls approved.
    Raises ValueError if the reviewer is blank or the calls file breaks a rule."""
    by = (by or "").strip()
    if not by:
        raise ValueError("a reviewer's name is required (--by)")
    calls = read_csv(calls_path)
    problems = check_calls(calls, proposed)
    if problems:
        raise ValueError("the calls file can't be approved:\n  " + "\n  ".join(problems))

    stamp = (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    approved_path = Path(approved_path)
    before = {r["adjustment_id"]: r for r in read_csv(approved_path)} if approved_path.exists() else {}
    rows, log = [], []
    for c in calls:
        rows.append({**c, "approved_by": by, "approved_at": stamp, "note": note})
        old = before.get(c["adjustment_id"])
        log.append({"approved_at": stamp, "approved_by": by, "adjustment_id": c["adjustment_id"],
                    "previous_clause": old["clause"] if old else "", "clause": c["clause"],
                    "action": "new" if old is None else ("same" if old["clause"] == c["clause"] else "changed"),
                    "note": note})
    _write(approved_path, APPROVED_COLUMNS, rows)
    _write(approval_log_path(approved_path), LOG_COLUMNS, log, append=True)
    return len(rows)


def approval_log_path(approved_path):
    """The log sits next to the approved file: approval_log.csv."""
    return Path(approved_path).with_name("approval_log.csv")


def load_approved(path=APPROVED_FILE):
    """Approved calls in the shape calc.py reads:
    {adjustment_id: {"right_call": "allow" or "reject", "bucket", "reason", "rating", "approved_by"}}.
    Only rows with a reviewer's name count. A missing file returns {}."""
    path = Path(path)
    if not path.exists():
        return {}
    out = {}
    for r in read_csv(path):
        if not r.get("approved_by", "").strip():
            continue
        bucket = CLAUSE_TO_BUCKET.get(r["clause"])
        out[r["adjustment_id"]] = {"right_call": "allow" if bucket else "reject", "bucket": bucket,
                                   "reason": r["reason"], "rating": r["rating"],
                                   "approved_by": r["approved_by"], "clause": r["clause"]}
    return out


# ---------------------------------------------------------------- review queue

QUEUE_COLUMNS = ["flag", "item", "detail", "dollar_effect", "action_needed"]


PRIORITY_FLAGS = ("TERMS_MISMATCH", "TIEOUT_FAIL", "BREACH", "FORECAST_BREACH")


def build_review_queue(figures, results, calls, checks=(), terms_problems=(), forecast_items=()):
    """Every item a person must clear before the certificate is final.
    Data problems and breaches (actual or forecast) come first; the rest go
    largest dollar effect first. forecast_items come from
    forecast.forecast_flags (FORECAST_BREACH, CURE_NEEDED, STEP_DOWN_SOON and
    forecast TIGHT). This function raises:

        ADDBACK_JUDGMENT  Claude rated a call medium or low, said no clause
                          fits, or the item has no approved call
        CAP_APPLIED       a cap trimmed an add-back bucket
        PRO_FORMA         an acquired company's pre-closing EBITDA is used
        TIGHT             a covenant with headroom under 10%
        TIEOUT_FAIL       a required tie-out check failed
        TERMS_MISMATCH    covenant_terms.csv differs from the agreement text
    """
    e = figures["ebitda"]
    queue = []

    def add(flag, item, detail, dollars, action):
        queue.append({"flag": flag, "item": item, "detail": detail,
                      "dollar_effect": round(abs(dollars), 2), "action_needed": action})

    for problem in terms_problems:
        add("TERMS_MISMATCH", "covenant_terms.csv", problem, 0, "Fix the terms file against the signed agreement")
    for c in checks:
        if c.get("required") and c["status"] == "fail":
            add("TIEOUT_FAIL", c["period"], c["check"], c["difference"], "Fix the data before the numbers are used")

    for it in e["items"]:
        call = calls.get(it["adjustment_id"])
        if call is None:
            add("ADDBACK_JUDGMENT", it["adjustment_id"], f"No approved call: {it['description']}",
                it["amount"], "Review and approve a call; until then it counts for nothing")
        elif call["right_call"] == "reject":
            add("ADDBACK_JUDGMENT", it["adjustment_id"],
                f"No clause fits, rejected ({call['rating']}): {it['description']}. {call['reason']}",
                it["amount"], "Confirm the rejection with management")
        elif call.get("rating") in ("medium", "low"):
            add("ADDBACK_JUDGMENT", it["adjustment_id"],
                f"Rated {call['rating']}, clause {call.get('clause', it['bucket'])}: {it['description']}. {call['reason']}",
                it["amount"], "Check the support behind the call")
        if it["bucket"] == "pro_forma" and it["counted"]:
            add("PRO_FORMA", it["adjustment_id"], it["description"], it["counted"],
                "Check the acquired company's statements behind the pro forma amount")

    b = e["buckets"]
    if b["transaction"] > e["transaction_allowed"]:
        add("CAP_APPLIED", "clause (g)", f"Acquisition costs {b['transaction']:,.2f} capped at "
            f"{e['transaction_allowed']:,.2f}", b["transaction"] - e["transaction_allowed"], "Confirm the cap")
    if b["capped"] > e["h_allowed"]:
        add("CAP_APPLIED", "clause (h)", f"Restructuring and synergies {b['capped']:,.2f} capped at 10% "
            f"= {e['h_allowed']:,.2f}", b["capped"] - e["h_allowed"], "Confirm the cap")

    for r in results:
        if r["status"] in ("tight", "breach"):
            add("TIGHT" if r["status"] == "tight" else "BREACH", r["covenant_id"],
                f"{r['name']}: headroom {r['headroom_pct']:.1f}%. {r['cushion_means']}", r["cushion"],
                "Tell the CFO before the certificate goes out")

    queue += list(forecast_items)
    queue.sort(key=lambda q: (q["flag"] not in PRIORITY_FLAGS, -q["dollar_effect"]))
    return queue


def write_review_queue(queue, path):
    rows = [{**q, "dollar_effect": f"{q['dollar_effect']:.2f}"} for q in queue]
    _write(path, QUEUE_COLUMNS, rows)
