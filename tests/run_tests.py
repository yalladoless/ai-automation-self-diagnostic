#!/usr/bin/env python3
"""Rule tests for the deterministic part, plus a build of every example.

Usage: python3 tests/run_tests.py
"""
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import compute  # noqa: E402
import render  # noqa: E402
import validate  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def base():
    answers = {
        "profile": {"client_name": "דנה", "business_name": "דנה בע\"מ", "business_type": "חנות", "team_size": "2-5",
                    "role": "owner", "monthly_tool_budget_ils": 500, "tools_in_use": [], "tech_comfort": 3,
                    "ai_experience": "some"},
        "pain": {"biggest_time_sink": "x", "stop_doing": "y", "goal_90_days": "z", "focus_area": "sales"},
        "tasks": [
            {"name": "לידים", "times_per_week": 10, "minutes_each": 10, "people": 1, "repetitive": "yes",
             "data_location": "system", "error_cost": "medium"},
            {"name": "פגישות", "times_per_week": 5, "minutes_each": 20, "people": 1, "repetitive": "yes",
             "data_location": "email_whatsapp", "error_cost": "low"},
            {"name": "דוחות", "times_per_week": 2, "minutes_each": 120, "people": 1, "repetitive": "yes",
             "data_location": "spreadsheet", "error_cost": "medium"},
        ],
        "readiness": {"decision_maker": "yes", "start_when": "now"},
    }
    analysis = {
        "client": {"name": "דנה", "business_name": "דנה בע\"מ", "business_type_short": "חנות", "focus": "sales"},
        "pain": "כאב", "outcome": "תוצאה",
        "tasks": [{"ref": 1, "pattern": "lead_capture", "today": "הזנת לידים"},
                  {"ref": 2, "pattern": "scheduling", "today": "תיאום פגישות"},
                  {"ref": 3, "pattern": "reporting", "today": "הכנת דוחות"}],
        "next_phase": [],
    }
    return answers, analysis


def run_rules():
    a, n = base()
    r = compute.compute(a, n)
    rows = {x["ref"]: x for x in r["tasks_debug"]}
    # task 1: 10*10/60 = 1.667h; saved = 1.667*0.9*1 = 1.5 -> impact 3; effort 2 -> quick win
    check("hours formula", abs(rows[1]["hours_week"] - 1.67) < 0.01, rows[1]["hours_week"])
    check("saved formula", abs(rows[1]["saved_week"] - 1.5) < 0.01, rows[1]["saved_week"])
    check("quick win placement", rows[1]["quadrant"] == "quick_win", rows[1])
    # task 3: 4h, saved 3.2 -> impact 4; effort 3 -> big project
    check("big project placement", rows[3]["quadrant"] == "big_project", rows[3])
    check("big project goes to next phase", r["next_phase"] and r["next_phase"][0]["from_task"] == 3)
    imp = r["impact"]
    check("net = value - cost exactly", imp["net_monthly"] == imp["value_monthly"] - imp["tool_cost_monthly"], imp)
    check("owner default hourly 150", imp["hourly_owner"] == 150)
    check("headline hours = sum of quick-win rows",
          float(imp["hours_week"]) == sum(x["saved_week"] for x in r["quick_wins"]), imp)

    # owned tool costs nothing
    a2, n2 = base()
    a2["profile"]["tools_in_use"] = ["calendly"]
    r2 = compute.compute(a2, n2)
    cal = [t for t in r2["tools"] if t["name"] == "Calendly"]
    check("owned tool shows as owned", cal and cal[0]["cost"] == "כבר אצלכם", r2["tools"])

    # budget 0 drops every paid tool
    a3, n3 = base()
    a3["profile"]["monthly_tool_budget_ils"] = 0
    r3 = compute.compute(a3, n3)
    check("budget is respected", r3["impact"]["tool_cost_monthly"] == 0, r3["impact"])
    check("dropped tools are reported", len(r3["notes"]["dropped_for_budget"]) > 0)

    # low tech comfort raises effort
    a4, n4 = base()
    a4["profile"]["tech_comfort"] = 1
    r4 = compute.compute(a4, n4)
    e1 = {x["ref"]: x["effort"] for x in r4["tasks_debug"]}[1]
    check("low tech comfort adds effort", e1 == 3, e1)

    # tiny tasks still produce 2 quick wins (promoted fill-ins)
    a5, n5 = base()
    for t in a5["tasks"]:
        t["times_per_week"], t["minutes_each"] = 1, 5
    r5 = compute.compute(a5, n5)
    check("at least two quick wins", len(r5["quick_wins"]) >= 2, len(r5["quick_wins"]))

    # decision maker "no" changes step 2
    a6, n6 = base()
    a6["readiness"]["decision_maker"] = "no"
    r6 = compute.compute(a6, n6)
    check("decision maker step", r6["next_steps"][1]["title"] == "שתפו את מי שמחליט")

    # stop_doing priority raises impact
    a8, n8 = base()
    n8["priority_ref"] = 2
    r8 = compute.compute(a8, n8)
    i0 = {x["ref"]: x["impact"] for x in r["tasks_debug"]}[2]
    i8 = {x["ref"]: x["impact"] for x in r8["tasks_debug"]}[2]
    check("priority task gets +1 impact", i8 == min(5, i0 + 1), (i0, i8))

    # Excel counts as Google Sheets
    a9, n9 = base()
    a9["profile"]["tools_in_use"] = ["Excel"]
    check("equivalent tool counts as owned", "google_sheets" in compute.owned_ids(compute.catalog()[0], ["Excel"]))

    # employee hours use the employee rate
    a10, n10 = base()
    for t in a10["tasks"]:
        t["who"] = "employee"
    r10 = compute.compute(a10, n10)
    check("employee rate lowers value", r10["impact"]["value_monthly"] < r["impact"]["value_monthly"])

    # per-seat tools multiply for several people
    a11, n11 = base()
    a11["tasks"][1]["who"] = "several"
    r11 = compute.compute(a11, n11)
    cal = [t for t in r11["tools"] if t["name"] == "Calendly"]
    check("per-seat cost for several people", cal and "2 משתמשים" in cal[0]["cost"], r11["tools"])

    # losing any tool moves the quick win out
    a12, n12 = base()
    a12["profile"]["monthly_tool_budget_ils"] = 60  # fits Calendly (43), not Zapier (108)
    r12 = compute.compute(a12, n12)
    check("task that lost a tool is moved", "הזנת לידים" in r12["notes"]["moved_to_next_phase"], r12["notes"])
    check("moved task shows in next phase", any(x["from_task"] == 1 for x in r12["next_phase"]), r12["next_phase"])

    # warnings
    a13, n13 = base()
    a13["tasks"][0]["times_per_week"] = 60
    r13 = compute.compute(a13, n13)
    check("big task warning", any("h/week" in w for w in r13["notes"]["warnings"]), r13["notes"])

    # loss and missed opportunity
    L = r["loss"]
    check("loss hours = all tasks", float(L["hours_week"]) == compute.round_half(sum(x["hours_week"] for x in r["tasks_debug"])), L)
    check("no opportunity data -> no missed value", L["missed"] is None)
    a14, n14 = base()
    a14["opportunity"] = {"monthly_inquiries": 100, "missed_share": "25_50", "avg_deal_ils": 1000}
    r14 = compute.compute(a14, n14)
    m = r14["loss"]["missed"]
    check("missed value = 100 x 0.375 x 0.5 x 0.2 x 1000", m and m["value_month"] == 3750, m)
    check("lead quick win makes 30% recoverable", m and m["recoverable_month"] == 1150, m)

    # a task with 0 time goes to the next phase
    a15, n15 = base()
    a15["tasks"].append({"name": "ביקורות", "times_per_week": 0, "minutes_each": 0, "people": 1, "repetitive": "yes",
                         "data_location": "system", "error_cost": "low"})
    n15["tasks"].append({"ref": 4, "pattern": "review_requests", "today": "לא מבקשים ביקורות"})
    r15 = compute.compute(a15, n15)
    check("zero-time task goes to next phase", any(x["from_task"] == 4 for x in r15["next_phase"]), r15["next_phase"])
    check("zero-time task not in loss bars", all(t["today"] != "לא מבקשים ביקורות" for t in r15["loss"]["tasks"]))

    # limits
    check("max 6 tools", len(r["tools"]) <= 6)
    check("max 4 plan days", len(r["plan"]) <= 4)

    # validator catches bad analysis
    a7, n7 = base()
    bad = copy.deepcopy(n7)
    bad["tasks"][0]["pattern"] = "made_up"
    bad["tasks"].pop()
    errs = validate.check(a7, bad)
    check("validator rejects unknown pattern", any("made_up" in e for e in errs), errs)
    check("validator rejects missing task", any("missing refs" in e for e in errs), errs)
    check("validator accepts good analysis", validate.check(*base()) == [], validate.check(*base()))

    # render contains brand + WA link
    html = render.render(r)
    check("render has 10 slides", html.count("<section") == 10)
    check("page numbers filled", "{PG}" not in html and "10 / 10" in html)
    check("loss slide present", "לאן הולכות השעות" in html)
    check("render has WhatsApp link", "wa.me/972542210906?text=" in html)
    check("render has contacts", "carmi@yalladoless.com" in html and "yalladoless.com" in html)
    check("gift footer on every slide", html.count('class="gift" href="https://yalladoless.com"') == 10)
    check("no placeholders left", "לדוגמה" not in html and "{{" not in html)


def run_examples():
    for d in sorted((ROOT / "examples").iterdir()):
        if not (d / "answers.json").exists():
            continue
        a = json.loads((d / "answers.json").read_text(encoding="utf-8"))
        n = json.loads((d / "analysis.json").read_text(encoding="utf-8"))
        errs = validate.check(a, n)
        check(f"example {d.name} validates", not errs, errs)
        if errs:
            continue
        r = compute.compute(a, n)
        (d / "report.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
        (d / "report.html").write_text(render.render(r), encoding="utf-8")
        check(f"example {d.name} has quick wins", len(r["quick_wins"]) >= 2)


if __name__ == "__main__":
    run_rules()
    run_examples()
    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
