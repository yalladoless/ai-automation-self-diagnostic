#!/usr/bin/env python3
"""Deterministic part of the diagnostic.

Reads the client's answers and the model's analysis, applies the fixed rules
in rules/method.md, and writes report.json. No judgement happens here: the
same inputs always give the same report.

Usage: python3 compute.py answers.json analysis.json report.json
"""
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "rules"

HOURLY_DEFAULT = {"owner": 150, "manager": 120, "employee": 80}
FIT = {"yes": 1.0, "partly": 0.6, "no": 0.25}
WEEKS_PER_MONTH = 4.33
MAX_QUICK_WINS = 6
MAX_TOOLS = 6
MAX_PLAN_DAYS = 4
MAX_NEXT_PHASE = 3
FOCUS_LABELS = {
    "marketing": "שיווק", "sales": "מכירות", "service": "שירות לקוחות",
    "operations": "תפעול", "finance": "כספים", "admin": "אדמיניסטרציה",
}
MONTHS_HE = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי",
             "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def catalog():
    t = load(RULES / "tools.json")
    rate = t["usd_to_ils"]
    tools = {}
    for x in t["tools"]:
        ils = x.get("ils_month")
        if ils is None:
            ils = x["usd_month"] * rate
        tools[x["id"]] = {**x, "ils_month": round(ils)}
    pats = {p["id"]: p for p in load(RULES / "task-patterns.json")["patterns"]}
    return tools, pats


def impact_score(saved, error_cost):
    if saved < 0.5:
        s = 1
    elif saved < 1:
        s = 2
    elif saved < 2:
        s = 3
    elif saved < 4:
        s = 4
    else:
        s = 5
    if error_cost == "high":
        s += 1
    return min(s, 5)


def effort_score(base, tech_comfort, data_location):
    e = base
    extra = 0
    if tech_comfort <= 2:
        extra += 1
    if data_location == "paper_or_head":
        extra += 1
    e += min(extra, 1)  # low comfort and paper data together add one step, not two
    if tech_comfort >= 4:
        e -= 1
    return max(1, min(5, e))


def quadrant(impact, effort):
    if impact >= 3:
        return "quick_win" if effort <= 2 else "big_project"
    return "fill_in" if effort <= 2 else "ignore"


def round_half(x):
    return math.floor(x * 2 + 0.5) / 2


def round_money(x):
    return int(math.floor(x / 50 + 0.5) * 50)


def words(s):
    return set(re.findall(r"[\u0590-\u05FFA-Za-z]{3,}", s))


def similar(a, b):
    """True when most words of a also appear in b (a next-phase idea that repeats a task)."""
    wa = words(a)
    return bool(wa) and len(wa & words(b)) / len(wa) >= 0.5


def fmt_hours(h):
    return str(int(h)) if h == int(h) else f"{h:.1f}"


def fmt_week(h):
    if h == 1:
        return "שעה בשבוע"
    if h == 2:
        return "שעתיים בשבוע"
    return f"{fmt_hours(h)} ש׳ בשבוע"


def fmt_setup(minutes):
    if minutes < 60:
        return f"{minutes} דק׳"
    h = minutes / 60
    if h == 1:
        return "שעה"
    if h == 2:
        return "שעתיים"
    return f"{fmt_hours(round_half(h))} ש׳"


SEATS_BY_TEAM = {"1": 1, "2-5": 2, "6-15": 5, "16-50": 5, "50+": 5}
EMPLOYEE_DEFAULT = 80
AI_TOOLS = {"chatgpt", "claude"}
BIG_TASK_HOURS = 10
HIGH_ROI_MULTIPLE = 30
MISSED_MID = {"under_10": 0.05, "10_25": 0.175, "25_50": 0.375, "over_50": 0.6}
DEFAULT_CLOSE_OF_10 = 2
LATE_LOST = 0.5  # a lead answered late is not always lost
RECOVER_SHARE = 0.3  # share of missed deals the lead-related quick wins can win back
LEAD_PATTERNS = {"lead_capture", "lead_followup", "quotes", "missed_calls"}
RECOVER_CAP_X_VALUE = 3  # without a goal, recoverable money is at most 3x the time value of the quick wins
MIN_QUICK_WINS = 2
DEFER_NOTE = " (אחרי בדיקת פרטיות)"
MANUAL_TOOLS = {"whatsapp_business"}  # ready messages sent by hand: a real step, but not "the first automation"


def owned_map(tools, in_use):
    """tool id -> the client's own word for it (same id, or an equivalent like Excel)."""
    out = {}
    for x in in_use:
        w = str(x).strip()
        for i, t in tools.items():
            if w.lower() == i or w.lower() in (e.lower() for e in t.get("equivalents", [])):
                out.setdefault(i, w)
    return out


def owned_ids(tools, in_use):
    return set(owned_map(tools, in_use))


def compute(answers, analysis, today=None):
    tools, pats = catalog()
    p = answers["profile"]
    owned_words = owned_map(tools, p.get("tools_in_use", []))
    owned = set(owned_words)
    owner_rate = p.get("hourly_value_ils") or HOURLY_DEFAULT.get(p.get("role"), 120)
    emp_rate = p.get("employee_hourly_ils") or EMPLOYEE_DEFAULT
    budget = p.get("monthly_tool_budget_ils", 0)
    comfort = int(p.get("tech_comfort", 3))
    no_ai = p.get("ai_experience") == "none"
    team_seats = SEATS_BY_TEAM.get(str(p.get("team_size")), 1)
    priority = set(analysis.get("priority_refs") or [])
    if analysis.get("priority_ref"):
        priority.add(analysis["priority_ref"])

    # ---- per task ----
    rows = []
    for a in analysis["tasks"]:
        t = answers["tasks"][a["ref"] - 1]
        pat = pats[a["pattern"]]
        task_tools = [i for i in (a.get("tools") or pat["tools"]) if i in tools]
        people = t.get("people") or 1
        hours = t["times_per_week"] * t["minutes_each"] * people / 60
        rate_auto = a.get("automation_rate", pat["automation_rate"])  # analysis may lower it, e.g. a manual one-tap send
        saved = hours * rate_auto * FIT[t["repetitive"]]
        who = t.get("who") or ("owner" if p.get("role") == "owner" else "employee")
        rate = owner_rate if who == "owner" else emp_rate  # "several" people: count at the employee rate
        imp = impact_score(saved, t["error_cost"])
        eff = effort_score(pat["base_effort"], comfort, t["data_location"])
        if task_tools and all(i in owned for i in task_tools):
            eff = max(1, eff - 1)
        if no_ai and any(i in AI_TOOLS for i in task_tools):
            eff = min(5, eff + 1)
        if a["ref"] in priority:  # the client's own pain: more impact, and simple fixes stay simple
            imp = min(5, imp + 1)
            if pat["base_effort"] <= 3:
                eff = min(eff, 2)
        rows.append({
            "ref": a["ref"], "name": t["name"], "pattern": pat["id"],
            "today": a.get("today") or t["name"],
            "solution": a.get("solution") or pat["solution"],
            "fix": a.get("fix") or pat.get("fix") or (a.get("solution") or pat["solution"]),
            "area": pat.get("area"),
            "leads": a["leads"] if "leads" in a else pat["id"] in LEAD_PATTERNS,
            "defer": bool(a.get("defer")),
            "first_step": a.get("first_step") or pat["first_step"],
            "tools": task_tools,
            "seats": team_seats if who == "several" else 1,
            "who": who, "priority": a["ref"] in priority,
            "hours_week": round(hours, 2), "saved_week": round(saved, 2),
            "hourly": rate, "impact": imp, "effort": eff,
            "quadrant": "deferred" if a.get("defer") else ("new" if hours == 0 else quadrant(imp, eff)),
        })

    by_saved = lambda r: (-r["saved_week"], r["effort"], r["ref"])
    qw = sorted([r for r in rows if r["quadrant"] == "quick_win"], key=by_saved)
    promoted = []
    if len(qw) < 2:  # always give at least two first steps
        fill = sorted([r for r in rows if r["quadrant"] == "fill_in"], key=by_saved)
        promoted = fill[: 2 - len(qw)]
        qw += promoted
    qw = qw[:MAX_QUICK_WINS]

    # ---- tools: unique, in quick-win order, savings split across a task's tools ----
    tool_rows, order = {}, []
    for r in qw:
        for i in r["tools"]:
            tl = tools[i]
            if i not in tool_rows:
                tool_rows[i] = {"id": i, "name": tl["name"], "does": tl["does"], "owned": i in owned,
                                "owned_word": owned_words.get(i),
                                "unit": 0 if i in owned else tl["ils_month"], "per_seat": tl.get("per_seat", False),
                                "seats": 1, "setup_minutes": tl["setup_minutes"], "saved_week": 0.0}
                order.append(i)
            tr = tool_rows[i]
            tr["seats"] = max(tr["seats"], r["seats"])
            tr["saved_week"] += r["saved_week"] / len(r["tools"])
    for tr in tool_rows.values():
        tr["cost_ils"] = tr["unit"] * (tr["seats"] if tr["per_seat"] else 1)
    chosen = [tool_rows[i] for i in order]

    # budget: drop the paid tool with the lowest saving per shekel until we fit
    dropped = []
    while sum(t["cost_ils"] for t in chosen) > budget:
        paid = [t for t in chosen if t["cost_ils"] > 0]
        if not paid:
            break
        worst = min(paid, key=lambda t: (t["saved_week"] / t["cost_ils"], -t["cost_ils"]))
        chosen.remove(worst)
        dropped.append(worst["name"])
    kept_ids = {t["id"] for t in chosen}

    # a quick win that loses any of its tools moves to the next phase
    moved = [r for r in qw if any(i not in kept_ids for i in r["tools"])]
    qw = [r for r in qw if r not in moved]
    # tools only used by moved tasks go too
    # still fewer than 2? promote tasks whose new tools fit what is left of the budget:
    # fill-ins first, then any other task with effort 4 or less, the biggest saving first
    if len(qw) < MIN_QUICK_WINS:
        room = budget - sum(t["cost_ils"] for t in chosen)

        def new_cost(r):
            seats = r["seats"]
            return sum(tools[i]["ils_month"] * (seats if tools[i].get("per_seat") else 1)
                       for i in r["tools"] if i not in kept_ids and i not in owned)
        pool = [r for r in rows if r not in qw and r not in moved and r["quadrant"] in ("fill_in", "big_project", "ignore")]
        cands = (sorted([r for r in pool if r["quadrant"] == "fill_in"], key=by_saved)
                 + sorted([r for r in pool if r["quadrant"] != "fill_in" and r["effort"] <= 4], key=by_saved))
        extra = []
        for r in cands:
            if len(qw) + len(extra) >= MIN_QUICK_WINS:
                break
            if new_cost(r) <= room:
                room -= new_cost(r)
                extra.append(r)
        for r in extra:
            promoted.append(r)
            qw.append(r)
            for i in r["tools"]:
                if i not in tool_rows:
                    tl = tools[i]
                    unit = 0 if i in owned else tl["ils_month"]
                    seats = r["seats"] if tl.get("per_seat") else 1
                    cost_i = unit * seats
                    tool_rows[i] = {"id": i, "name": tl["name"], "does": tl["does"], "owned": i in owned,
                                    "owned_word": owned_words.get(i), "unit": unit,
                                    "per_seat": tl.get("per_seat", False), "seats": seats,
                                    "setup_minutes": tl["setup_minutes"], "saved_week": 0.0, "cost_ils": cost_i}
                    chosen.append(tool_rows[i])
                tool_rows[i]["saved_week"] += max(0.5, round_half(r["saved_week"])) / len(r["tools"])
    used = {i for r in qw for i in r["tools"]}
    chosen = [t for t in chosen if t["id"] in used][:MAX_TOOLS]
    kept_ids = {t["id"] for t in chosen}
    for i, r in enumerate(qw, 1):
        r["qw_no"] = i
        r["saved_round"] = max(0.5, round_half(r["saved_week"]))

    # ---- money ----
    saved_total = sum(r["saved_round"] for r in qw)
    value = round_money(sum(r["saved_round"] * WEEKS_PER_MONTH * r["hourly"] for r in qw))
    cost = int(sum(t["cost_ils"] for t in chosen))
    net = value - cost
    paid_count = sum(1 for t in chosen if t["cost_ils"] > 0)

    # ---- plan ----
    plan_src = sorted(qw, key=lambda r: (r["effort"], -r["saved_week"], r["ref"]))[:MAX_PLAN_DAYS]
    plan = [{"day": d, "action": r["first_step"],
             "tool": next((tools[i]["name"] for i in r["tools"] if i in kept_ids), "בלי כלי חדש")}
            for d, r in enumerate(plan_src, 1)]
    rd = answers.get("readiness", {})
    when = {"now": "השבוע", "month": "החודש", "quarter": "ברבעון הקרוב"}.get(rd.get("start_when"), "השבוע")

    # ---- next phase ----
    next_phase_dups = []
    def tool_names(ids):
        return " + ".join(tools[i]["name"] + (" (כבר אצלכם)" if i in owned else "") for i in ids) or "פתרון מותאם"
    rates_used = sorted({r["who"] for r in qw})
    deferred = [r for r in rows if r["quadrant"] == "deferred"]
    big = (deferred + sorted([r for r in rows if r["quadrant"] == "big_project" and r not in qw], key=by_saved)
           + moved + [r for r in rows if r["quadrant"] == "new"])
    def defer_title(r):
        t = r["solution"] or r["today"]
        return t if (not r["defer"] or "פרטיות" in t) else t + DEFER_NOTE  # never say "privacy" twice
    nxt = [{"title": defer_title(r), "tools": tool_names(r["tools"]), "from_task": r["ref"], "deferred": r["defer"]}
           for r in big[:MAX_NEXT_PHASE]]
    shown_refs = {x["from_task"] for x in nxt}
    for x in analysis.get("next_phase", []):
        if len(nxt) >= MAX_NEXT_PHASE:
            break
        dup = next((y for y in nxt if similar(x["title"], y["title"])), None)
        if (x.get("ref") and x["ref"] in shown_refs) or dup:
            next_phase_dups.append(x["title"])
            continue
        nxt.append({"title": x["title"], "tools": x.get("tools", ""), "from_task": None})

    # ---- next steps ----
    if not qw:
        pick = "לפי התקציב שבחרתם אין עדיין צעד מוכן. בשיחת ההמשך נבחר יחד את הצעד הראשון."
    elif len(qw) == 1:
        pick = "התחילו מהניצחון המהיר, ועברו לשלב הבא כשהוא עובד."
    elif len(qw) <= 3:
        pick = "התחילו מהניצחון המהיר הראשון, ועברו לניצחון הבא כשהוא עובד."
    else:
        pick = "בחרו 2–3 ניצחונות מהירים להתחיל בהם."
    steps = [{"title": "עברו על הדוח הזה", "text": pick}]
    if rd.get("decision_maker") == "no":
        steps.append({"title": "שתפו את מי שמחליט", "text": f"העבירו את הדוח למי שמאשר כלים ותקציב, והציגו את ההחזר החודשי. אפשר להתחיל {when}."})
    else:
        automates = any(i not in MANUAL_TOOLS for r in qw for i in r["tools"])
        if not qw:
            first = "נבחר יחד את הצעד הראשון ונקים אותו"
        elif saved_total < 1 or not automates:
            first = "נעבור יחד על ההקמה של הצעד הראשון"
        else:
            first = "נעבור יחד על ההקמה ונעלה את האוטומציה הראשונה"
        steps.append({"title": "קבעו שיחת המשך חינם", "text": f"{first} {when}."})

    # ---- warnings for the operator ----
    warnings = []
    for t in next_phase_dups:
        warnings.append(f"next_phase item '{t}' repeats a task already in the next phase; it was left out")
    for r in rows:
        if r["hours_week"] >= BIG_TASK_HOURS:
            warnings.append(f"task {r['ref']} takes {r['hours_week']} h/week by itself; confirm the numbers")
    if net < 0:
        warnings.append("net monthly result is negative")
    if dropped:
        warnings.append("tools dropped for budget: " + ", ".join(dropped) + "; check the pain/outcome text still holds")
    if cost and value / cost > HIGH_ROI_MULTIPLE:
        warnings.append(f"value is {round(value / cost)}x the tool cost; double-check the biggest saving before sending")
    vals = [r["saved_round"] * WEEKS_PER_MONTH * r["hourly"] for r in qw]
    if len(vals) >= 3 and max(vals) / sum(vals) > 0.6:
        top = qw[vals.index(max(vals))]
        warnings.append(f"task {top['ref']} gives most of the value; make sure its pattern and tool really fit")
    if len(qw) < MIN_QUICK_WINS:
        warnings.append(f"only {len(qw)} quick win(s) after the budget; look for a free tool or raise the budget with the client")
    pareas = [r["area"] for r in rows if r["priority"] and r["area"] in FOCUS_LABELS]
    focus = analysis["client"]["focus"]
    if pareas and focus not in pareas:
        warnings.append(f"focus is '{focus}' but the priority tasks are in {sorted(set(pareas))}; "
                        "check that the focus describes the client's main pain")
    for r in rows:
        if r["priority"] and r not in qw:
            where = "moved to the next phase for budget" if r in moved else r["quadrant"]
            warnings.append(f"task {r['ref']} is the client's own priority but is not a quick win ({where}); "
                            "check the pattern, and make sure pain/outcome do not promise it")

    if answers.get("date"):
        today = date.fromisoformat(answers["date"])
    # ---- what it costs today ----
    lost_hours = sum(r["hours_week"] for r in rows)
    lost_money = round_money(sum(r["hours_week"] * WEEKS_PER_MONTH * r["hourly"] for r in rows))
    top = sorted([r for r in rows if r["hours_week"] > 0], key=lambda r: -r["hours_week"])[:6]
    op = answers.get("opportunity", {}) or {}
    missed = None
    if op.get("monthly_inquiries") and op.get("missed_share") in MISSED_MID and op.get("avg_deal_ils"):
        close = (op.get("close_of_10") or DEFAULT_CLOSE_OF_10) / 10
        missed_leads = op["monthly_inquiries"] * MISSED_MID[op["missed_share"]] * LATE_LOST
        c10 = round(close * 10, 2)  # shown as the client gave it, so the slide's numbers add up
        leads_shown = round(missed_leads, 1) if missed_leads < 1 else round(missed_leads)
        deals = leads_shown * c10 / 10
        missed = {
            "leads_month": leads_shown,
            "leads_year": round(missed_leads * 12),
            "deals_month": round(deals, 1),
            "value_month": round_money(deals * op["avg_deal_ils"]),
            "close_of_10": int(c10) if c10 == int(c10) else c10,
            "recoverable_month": 0,
            "recoverable_deals_month": 0,
            "recover_cap": None,
            "headline": "money",
        }
        if any(r["leads"] for r in qw):
            goal = analysis.get("goal_deals_month")
            if goal:
                cap, missed["recover_cap"] = goal * op["avg_deal_ils"], "goal"
            else:
                cap, missed["recover_cap"] = RECOVER_CAP_X_VALUE * value, "time_value"
            missed["recoverable_month"] = round_money(min(missed["value_month"] * RECOVER_SHARE, cap))
            missed["recoverable_deals_month"] = round(missed["recoverable_month"] / op["avg_deal_ils"], 2)
        if missed["value_month"] > 10 * max(lost_money, 1):
            missed["headline"] = "deals"  # a huge shekel number looks like a promise; show deals instead
            warnings.append("missed-opportunity value is over 10x the time cost; the slide shows deals a month, "
                            "confirm inquiries and deal value")
    loss = {
        "hours_week": fmt_hours(round_half(lost_hours)),
        "money_month": lost_money,
        "tasks": [{"today": r["today"], "hours_week": fmt_hours(round_half(r["hours_week"])) if r["hours_week"] >= 0.5 else "פחות מחצי",
                   "share": round(r["hours_week"] / top[0]["hours_week"], 3) if top and top[0]["hours_week"] else 0,
                   "quick_win": r in qw} for r in top],
        "missed": missed,
    }

    today = today or date.today()
    c = analysis["client"]
    quad_lists = {q: [x["fix"] for x in sorted([x for x in rows if x["quadrant"] == q and x not in qw], key=by_saved)]
                  for q in ("big_project", "fill_in", "ignore")}
    return {
        "cover": {"client_name": c.get("business_name") or c["name"], "contact_name": c["name"],
                  "date": f"{MONTHS_HE[today.month - 1]} {today.year}",
                  "business_type": c["business_type_short"], "focus": FOCUS_LABELS[c["focus"]]},
        "loss": loss,
        "summary": {"pain": analysis["pain"], "outcome": analysis["outcome"],
                    "hours_week": fmt_hours(saved_total), "saved_hours": saved_total,
                    "lost_hours": fmt_hours(round_half(lost_hours)), "focus": FOCUS_LABELS[c["focus"]]},
        "matrix": {"quick_wins": [{"no": x["qw_no"], "fix": x["fix"]} for x in qw], "big_project": quad_lists["big_project"][:3],
                   "fill_in": quad_lists["fill_in"][:3], "ignore": quad_lists["ignore"][:3]},
        "quick_wins": [{"no": x["qw_no"], "today": x["today"], "solution": x["solution"], "fix": x["fix"],
                        "saved_week": x["saved_round"], "promoted": x in promoted} for x in qw],
        "tools": [{"name": t["name"], "does": t["does"],
                   "cost": ("כבר אצלכם" if t["owned"] else None) or ("חינם" if t["cost_ils"] == 0 else
                           f"{t['cost_ils']} ₪ לחודש" + (f" ({t['seats']} משתמשים)" if t["per_seat"] and t["seats"] > 1 else "")),
                   "setup": fmt_setup(t["setup_minutes"]),
                   "saving": fmt_week(round_half(t['saved_week'])) if t['saved_week'] >= 0.75 else "עד שעה בשבוע"} for t in chosen],
        "plan": plan,
        "plan_kicker": f"מתחילים {when}",
        "next_phase": nxt,
        "impact": {"net_monthly": net, "value_monthly": value, "hours_week": fmt_hours(saved_total),
                   "saved_hours": saved_total, "quick_win_count": len(qw),
                   "tool_cost_monthly": cost, "tool_count": len(chosen), "paid_tool_count": paid_count,
                   "hourly_owner": owner_rate, "hourly_employee": emp_rate, "rates_used": rates_used},
        "next_steps": steps,
        "notes": {"dropped_for_budget": dropped, "moved_to_next_phase": [x["today"] for x in moved],
                  "deferred": [x["today"] for x in rows if x["defer"]],
                  "warnings": warnings},
        "tasks_debug": rows,
    }


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    answers, analysis = load(sys.argv[1]), load(sys.argv[2])
    report = compute(answers, analysis)
    Path(sys.argv[3]).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"report: {len(report['quick_wins'])} quick wins, {len(report['tools'])} tools, "
          f"net ₪{report['impact']['net_monthly']}/month")
    for w in report["notes"]["warnings"]:
        print("WARNING:", w)


if __name__ == "__main__":
    main()
