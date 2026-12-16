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
    # 100 x 0.375 x 0.5 = 18.75 leads, shown as 19; the ₪ follows what the slide shows: 19 x 0.2 x 1000
    check("missed value = shown leads x close x deal", m and m["leads_month"] == 19 and m["value_month"] == 3800, m)
    check("lead quick win makes 30% recoverable", m and m["recoverable_month"] == 1150, m)

    # a task with 0 time goes to the next phase
    a15, n15 = base()
    a15["tasks"].append({"name": "ביקורות", "times_per_week": 0, "minutes_each": 0, "people": 1, "repetitive": "yes",
                         "data_location": "system", "error_cost": "low"})
    n15["tasks"].append({"ref": 4, "pattern": "review_requests", "today": "לא מבקשים ביקורות"})
    r15 = compute.compute(a15, n15)
    check("zero-time task goes to next phase", any(x["from_task"] == 4 for x in r15["next_phase"]), r15["next_phase"])
    check("zero-time task not in loss bars", all(t["today"] != "לא מבקשים ביקורות" for t in r15["loss"]["tasks"]))

    # ---- QA fixes, Dec 2026 ----
    # the matrix shows the fix, not the problem
    pats = compute.catalog()[1]
    mx = r["matrix"]
    labels = [x["fix"] for x in mx["quick_wins"]] + mx["big_project"] + mx["fill_in"] + mx["ignore"]
    todays = {x["today"] for x in r["tasks_debug"]}
    check("matrix shows fix labels, not today texts", labels and not (set(labels) & todays), labels)
    check("matrix quick win uses the pattern fix", mx["quick_wins"][0]["fix"] == pats["lead_capture"]["fix"], mx)
    check("every pattern but custom has a fix of 30 characters or less",
          all(p["id"] == "custom" or 0 < len(p.get("fix", "")) <= 30 for p in pats.values()))
    af, nf = base()
    nf["tasks"][0]["solution"], nf["tasks"][0]["fix"] = "פתרון אחר", "תיקון אחר"
    rf = compute.compute(af, nf)
    check("analysis fix overrides the pattern fix", rf["matrix"]["quick_wins"][0]["fix"] == "תיקון אחר", rf["matrix"])
    del nf["tasks"][0]["fix"]
    check("validator wants fix when solution changes", any("fix" in e for e in validate.check(af, nf)))
    html_m = render.render(r)
    mx_html = html_m.split("מטריצת השפעה")[1].split("<section")[0]
    check("matrix slide has no today text", not any(t in mx_html for t in todays), mx_html[:200])

    # low comfort and paper data add one step together, not two
    check("comfort + paper add one effort step", compute.effort_score(2, 1, "paper_or_head") == 3)

    # budget 0: a big project with free tools is promoted, so the report is not empty
    rb = r3
    check("budget 0 still gives a quick win from free tools", any(x["no"] for x in rb["quick_wins"])
          and 3 in [x["ref"] for x in rb["tasks_debug"] if x.get("qw_no")], rb["quick_wins"])
    a0, n0 = base()
    a0["profile"]["monthly_tool_budget_ils"] = 0
    for t in n0["tasks"]:
        t["tools"] = ["zapier"]
    r0 = compute.compute(a0, n0)
    check("no quick wins gives a warning", any("quick win(s)" in w for w in r0["notes"]["warnings"]), r0["notes"])
    check("no quick wins: next step does not say start from the first", "הראשון," not in r0["next_steps"][0]["text"], r0["next_steps"][0])
    h0 = render.render(r0)
    check("no quick wins renders empty states", "אין עדיין ניצחון מהיר" in h0 and "תוכנית 0" not in h0
          and "על פני 0" not in h0, "")

    # recoverable money is capped
    ag, ng = base()
    ag["opportunity"] = {"monthly_inquiries": 100, "missed_share": "25_50", "avg_deal_ils": 1000}
    ng["goal_deals_month"] = 0.5
    rg = compute.compute(ag, ng)
    check("recoverable capped by the client's goal", rg["loss"]["missed"]["recoverable_month"] == 500, rg["loss"]["missed"])
    ah, nh = base()
    ah["opportunity"] = {"monthly_inquiries": 2000, "missed_share": "over_50", "avg_deal_ils": 50000}
    rh = compute.compute(ah, nh)
    mh = rh["loss"]["missed"]
    check("recoverable capped at 3x the time value", mh["recoverable_month"] <= 3 * rh["impact"]["value_monthly"] + 50, mh)
    check("huge missed value shows deals, not shekels", mh["headline"] == "deals" and "עסקאות" in render.render(rh), mh)
    check("missed check", validate.check(ag, ng) == [], validate.check(ag, ng))

    # under one lost lead a month is shown per year
    al, nl = base()
    al["opportunity"] = {"monthly_inquiries": 13.5, "missed_share": "under_10", "avg_deal_ils": 9000, "close_of_10": 4}
    rl = compute.compute(al, nl)
    ml = rl["loss"]["missed"]
    check("leads under one a month are shown per year", ml["leads_month"] < 1 and "פניות בשנה" in render.render(rl), ml)

    # faq answers alone does not make money recoverable; an explicit leads flag does
    aq, nq = base()
    aq["opportunity"] = {"monthly_inquiries": 100, "missed_share": "25_50", "avg_deal_ils": 1000}
    nq["tasks"][0]["pattern"] = "faq_answers"
    check("faq answers is not a lead fix", compute.compute(aq, nq)["loss"]["missed"]["recoverable_month"] == 0)
    nq["tasks"][0]["leads"] = True
    check("leads flag makes it a lead fix", compute.compute(aq, nq)["loss"]["missed"]["recoverable_month"] > 0)

    # focus should follow the priority tasks
    af2, nf2 = base()
    nf2["client"]["focus"] = "marketing"
    nf2["priority_refs"] = [1]
    rf2 = compute.compute(af2, nf2)
    check("focus mismatch warning", any("focus is" in w for w in rf2["notes"]["warnings"]), rf2["notes"])

    # several people count at the employee rate
    as_, ns_ = base()
    as_["tasks"][0]["who"] = "several"
    rs = compute.compute(as_, ns_)
    check("several people use the employee rate", {x["ref"]: x["hourly"] for x in rs["tasks_debug"]}[1] == 80)

    # a deferred task skips the matrix and goes to the next phase with a note
    ad, nd = base()
    nd["tasks"][0]["defer"] = True
    rd_ = compute.compute(ad, nd)
    check("deferred task is not a quick win", all(x["today"] != "הזנת לידים" for x in rd_["quick_wins"]), rd_["quick_wins"])
    check("deferred task leads the next phase with a note",
          rd_["next_phase"][0]["from_task"] == 1 and "בדיקת פרטיות" in rd_["next_phase"][0]["title"], rd_["next_phase"])

    # tool count wording
    check("one paid tool wording", render.tool_note({"tool_count": 1, "paid_tool_count": 1}) == "כלי אחד בתשלום")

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


def run_review_fixes():
    """The judge's five must-change items from the Dec 16 fix review."""
    # 1. a changed tool needs its own text, or the slide promises what the old tool does
    a, n = base()
    n["tasks"][1]["tools"] = ["whatsapp_business"]
    errs = validate.check(a, n)
    check("changed tools without own text is rejected", any("changes the tools" in x for x in errs), errs)
    n["tasks"][1].update(solution="תזכורת מוכנה בוואטסאפ, נשלחת בלחיצה", first_step="שמרו הודעת תזכורת כתשובה מהירה",
                         fix="תזכורת מוכנה בוואטסאפ", automation_rate=0.6)
    check("changed tools with own text is accepted", validate.check(a, n) == [], validate.check(a, n))
    r = compute.compute(a, n)
    row = {x["ref"]: x for x in r["tasks_debug"]}[2]
    check("automation_rate override lowers the saving", abs(row["saved_week"] - row["hours_week"] * 0.6) < 0.01, row)
    h = render.render(r)
    check("no 'goes out by itself' text with the changed tool", "יוצאת לבד" not in h, "")
    bad = copy.deepcopy(n)
    bad["tasks"][1]["automation_rate"] = 1.5
    check("automation_rate above 1 is rejected", any("automation_rate" in x for x in validate.check(a, bad)))

    # 2 + 3. huge missed value: deals everywhere, numbers add up, one "בחודש"
    av, nv = base()
    av["opportunity"] = {"monthly_inquiries": 280, "missed_share": "over_50", "avg_deal_ils": 57500, "close_of_10": 1.25}
    nv["goal_deals_month"] = 0.75
    rv = compute.compute(av, nv)
    mv = rv["loss"]["missed"]
    check("close rate kept as given", mv["close_of_10"] == 1.25, mv)
    check("deals = shown leads x shown close", mv["deals_month"] == round(mv["leads_month"] * 0.125, 1), mv)
    hv = render.render(rv)
    loss_note = hv.split("הזדמנויות שמתפספסות")[1].split("</div></div>")[0]
    check("loss note names the month once", loss_note.count("חודש") == 1, loss_note)
    check("impact slide shows extra deals, not ₪", "9 עסקאות בשנה" in hv and "ועוד כ-₪" not in hv, mv)

    # 4. small and empty results read as real results
    a4, n4 = base()
    a4["profile"]["monthly_tool_budget_ils"] = 0
    for t in a4["tasks"]:
        t["times_per_week"], t["minutes_each"] = 1, 20
    r4 = compute.compute(a4, n4)
    h4 = render.render(r4)
    if 0 < r4["impact"]["saved_hours"] < 1:
        check("under one hour shows minutes", "30 דק׳" in h4 and ">0.5<" not in h4, r4["impact"])
        check("small saving does not promise the first automation", "האוטומציה הראשונה" not in h4, r4["next_steps"])
    a0, n0 = base()
    a0["profile"]["monthly_tool_budget_ils"] = 0
    for t in n0["tasks"]:
        t["tools"] = ["zapier"]
    h0 = render.render(compute.compute(a0, n0))
    check("no quick wins: no ₪0 net and no 0 hours", ">₪0<" not in h0 and ">0<" not in h0 and "—" in h0, "")
    check("no quick wins: next step picks the first step together", "נבחר יחד את הצעד הראשון ונקים אותו" in h0)
    check("free tools show 'חינם' not ₪0", render.s_impact({"impact": {
        "net_monthly": 150, "value_monthly": 150, "hours_week": "0.5", "saved_hours": 0.5, "quick_win_count": 1,
        "tool_cost_monthly": 0, "tool_count": 1, "paid_tool_count": 0, "hourly_owner": 150, "hourly_employee": 80,
        "rates_used": ["employee"]}}).count("₪0") == 0)

    a5, n5 = base()
    n5["tasks"][0].update(tools=["whatsapp_business"], solution="הודעה מוכנה בוואטסאפ", first_step="שמרו הודעה מוכנה",
                          fix="הודעה מוכנה בוואטסאפ")
    n5["tasks"][1].update(tools=["whatsapp_business"], solution="תזכורת מוכנה בוואטסאפ", first_step="שמרו תזכורת",
                          fix="תזכורת מוכנה בוואטסאפ")
    r5 = compute.compute(a5, n5)
    check("ready WhatsApp messages are not called the first automation",
          all("האוטומציה הראשונה" not in x["text"] for x in r5["next_steps"]) or any(
              i != "whatsapp_business" for q in r5["tasks_debug"] if q.get("qw_no") for i in q["tools"]), r5["next_steps"])
    check("one hour reads as 'שעה'", "שעה שתוכלו לחסוך" in render.summary_hero({"saved_hours": 1, "hours_week": "1"}))

    # 5. a deferred task shows once, with one privacy note
    ad, nd = base()
    nd["tasks"][0].update(defer=True, solution="סימון בעיות בחוזים בעזרת AI, רק אחרי בדיקת פרטיות", fix="סימון בעיות בחוזים")
    nd["next_phase"] = [{"title": "בדיקת חוזים בעזרת AI, אחרי בדיקת פרטיות", "tools": "Claude"}]
    rd = compute.compute(ad, nd)
    titles = [x["title"] for x in rd["next_phase"]]
    check("deferred task shows once in the next phase", sum("חוזים" in t for t in titles) == 1, titles)
    check("privacy note not doubled", all(t.count("פרטיות") <= 1 for t in titles), titles)
    check("repeated next-phase idea gives a warning", any("repeats a task" in w for w in rd["notes"]["warnings"]))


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
    run_review_fixes()
    run_examples()
    print(f"\n{'ALL PASSED' if not FAILS else str(len(FAILS)) + ' FAILED'}")
    sys.exit(1 if FAILS else 0)
