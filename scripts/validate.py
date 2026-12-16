#!/usr/bin/env python3
"""Check the client's answers and the model's analysis before computing.

Usage: python3 validate.py answers.json analysis.json
Exit code 0 = valid. Each problem is printed on its own line.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOCUS = {"marketing", "sales", "service", "operations", "finance", "admin"}
LIMITS = {"pain": 140, "outcome": 140, "today": 60, "solution": 70, "first_step": 80, "business_type_short": 40, "fix": 30}


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def check(answers, analysis):
    errs = []
    tools = {t["id"] for t in load(ROOT / "rules/tools.json")["tools"]}
    pats = {p["id"]: p for p in load(ROOT / "rules/task-patterns.json")["patterns"]}

    # answers
    p = answers.get("profile", {})
    for k in ("client_name", "business_name", "business_type", "role", "monthly_tool_budget_ils", "tech_comfort"):
        if p.get(k) in (None, ""):
            errs.append(f"answers.profile.{k} is missing")
    if p.get("role") not in ("owner", "manager", "employee"):
        errs.append("answers.profile.role must be owner, manager or employee")
    if not 1 <= int(p.get("tech_comfort", 0) or 0) <= 5:
        errs.append("answers.profile.tech_comfort must be 1-5")
    tasks = answers.get("tasks", [])
    if not 1 <= len(tasks) <= 8:
        errs.append(f"answers.tasks must have 1-8 items, has {len(tasks)}")
    for i, t in enumerate(tasks, 1):
        for k, ok in (("repetitive", {"yes", "partly", "no"}),
                      ("data_location", {"system", "spreadsheet", "email_whatsapp", "paper_or_head"}),
                      ("error_cost", {"low", "medium", "high"})):
            if t.get(k) not in ok:
                errs.append(f"answers.tasks[{i}].{k} must be one of {sorted(ok)}")
        for k in ("times_per_week", "minutes_each"):
            v = t.get(k)
            if not isinstance(v, (int, float)) or v < 0:
                errs.append(f"answers.tasks[{i}].{k} must be a number, 0 or more")
            elif k == "minutes_each" and v > 600:
                errs.append(f"answers.tasks[{i}].minutes_each looks wrong ({v}); confirm with the client")

    # analysis
    c = analysis.get("client", {})
    for k in ("name", "business_type_short", "focus"):
        if not c.get(k):
            errs.append(f"analysis.client.{k} is missing")
    if c.get("focus") not in FOCUS:
        errs.append(f"analysis.client.focus must be one of {sorted(FOCUS)}")
    for k in ("pain", "outcome"):
        if not analysis.get(k):
            errs.append(f"analysis.{k} is missing")
    seen = set()
    for j, a in enumerate(analysis.get("tasks", []), 1):
        ref = a.get("ref")
        if not isinstance(ref, int) or not 1 <= ref <= len(tasks):
            errs.append(f"analysis.tasks[{j}].ref {ref} does not point to a task in answers")
        elif ref in seen:
            errs.append(f"analysis.tasks[{j}].ref {ref} is used twice")
        seen.add(ref)
        if a.get("pattern") not in pats:
            errs.append(f"analysis.tasks[{j}].pattern '{a.get('pattern')}' is not in rules/task-patterns.json")
        if a.get("pattern") == "custom":
            for k in ("solution", "first_step", "fix"):
                if not a.get(k):
                    errs.append(f"analysis.tasks[{j}] uses pattern custom, so {k} is required")
        elif a.get("solution") and not a.get("fix"):
            errs.append(f"analysis.tasks[{j}] changes the solution, so fix (the matrix label) is required too")
        if a.get("pattern") in pats and a.get("pattern") != "custom" and a.get("tools") is not None \
                and sorted(a["tools"]) != sorted(pats[a["pattern"]]["tools"]):
            for k in ("solution", "first_step", "fix"):
                if not a.get(k):
                    errs.append(f"analysis.tasks[{j}] changes the tools, so write {k} for the new tool too; "
                                "the pattern's text promises what its own tool does")
        ar = a.get("automation_rate")
        if ar is not None and (not isinstance(ar, (int, float)) or not 0 < ar <= 1):
            errs.append(f"analysis.tasks[{j}].automation_rate must be a number above 0 and up to 1")
        for k in ("defer", "leads"):
            if k in a and not isinstance(a[k], bool):
                errs.append(f"analysis.tasks[{j}].{k} must be true or false")
        for tid in a.get("tools", []) or []:
            if tid not in tools:
                errs.append(f"analysis.tasks[{j}].tools has unknown tool '{tid}'")
    if len(seen) != len(tasks):
        missing = sorted(set(range(1, len(tasks) + 1)) - seen)
        errs.append(f"analysis.tasks must cover every answered task; missing refs {missing}")
    prs = list(analysis.get("priority_refs") or []) + ([analysis["priority_ref"]] if analysis.get("priority_ref") else [])
    if len(set(prs)) > 2:
        errs.append("analysis.priority_refs can name at most 2 tasks")
    for pr in prs:
        if not isinstance(pr, int) or not 1 <= pr <= len(tasks):
            errs.append(f"analysis.priority_refs {pr} does not point to a task in answers")
    op = answers.get("opportunity") or {}
    if op.get("missed_share") is not None and op["missed_share"] not in {"under_10", "10_25", "25_50", "over_50"}:
        errs.append("answers.opportunity.missed_share must be under_10, 10_25, 25_50 or over_50")
    if op.get("close_of_10") is not None and not 0 <= op["close_of_10"] <= 10:
        errs.append("answers.opportunity.close_of_10 must be 0-10")
    for k, ok in (("team_size", {"1", "2-5", "6-15", "16-50", "50+"}), ("ai_experience", {"none", "some", "daily"})):
        if p.get(k) is not None and str(p.get(k)) not in ok:
            errs.append(f"answers.profile.{k} must be one of {sorted(ok)}")
    rd = answers.get("readiness", {})
    for k, ok in (("decision_maker", {"yes", "no"}), ("start_when", {"now", "month", "quarter"})):
        if rd.get(k) is not None and rd.get(k) not in ok:
            errs.append(f"answers.readiness.{k} must be one of {sorted(ok)}")
    for i, t in enumerate(tasks, 1):
        if t.get("who") not in (None, "owner", "employee", "several"):
            errs.append(f"answers.tasks[{i}].who must be owner, employee or several")
    g = analysis.get("goal_deals_month")
    if g is not None and (not isinstance(g, (int, float)) or g <= 0):
        errs.append("analysis.goal_deals_month must be a number above 0 (deals a month the client wants to add)")
    if len(analysis.get("next_phase", [])) > 3:
        errs.append("analysis.next_phase has more than 3 items")

    # text lengths (they must fit the slides)
    def length(path, s):
        lim = LIMITS[path.split(".")[-1]]
        if s and len(s) > lim:
            errs.append(f"{path} is {len(s)} characters; the slide fits {lim}")
    length("analysis.pain", analysis.get("pain", ""))
    length("analysis.outcome", analysis.get("outcome", ""))
    length("analysis.client.business_type_short", c.get("business_type_short", ""))
    for j, a in enumerate(analysis.get("tasks", []), 1):
        for k in ("today", "solution", "first_step", "fix"):
            length(f"analysis.tasks[{j}].{k}", a.get(k, ""))
    return errs


def notices(answers):
    """Not errors: things the operator should know."""
    out = []
    cat = load(ROOT / "rules/tools.json")["tools"]
    known = {t["id"] for t in cat} | {e.lower() for t in cat for e in t.get("equivalents", [])}
    for x in answers.get("profile", {}).get("tools_in_use", []):
        if str(x).strip().lower() not in known:
            out.append(f"tool in use '{x}' is not in the catalog; it is kept as context only")
    return out


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    answers = load(sys.argv[1])
    for n in notices(answers):
        print("NOTE:", n)
    errs = check(answers, load(sys.argv[2]))
    for e in errs:
        print("ERROR:", e)
    if errs:
        sys.exit(1)
    print("valid")


if __name__ == "__main__":
    main()
