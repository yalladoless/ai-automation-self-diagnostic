#!/usr/bin/env python3
"""Turn report.json into the 10-slide HTML report.

Usage: python3 render.py report.json report.html
Open the HTML in a browser. Arrow keys page through. Print to PDF gives one slide per page.
"""
import html
import json
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from compute import fmt_week  # noqa: E402
BRAND = json.loads((ROOT / "templates/brand.json").read_text(encoding="utf-8"))
SHELL = (ROOT / "templates/report.html").read_text(encoding="utf-8")
LOGO = (ROOT / "assets/logo.svg").read_text(encoding="utf-8")


def e(s):
    return html.escape(str(s))


def money(n):
    return f"₪{n:,}" if n >= 0 else f"-₪{abs(n):,}"


def page(n, total=10):
    site = BRAND["site"]
    gift = (f'<a class="gift" href="https://{site}" target="_blank" rel="noopener">'
            f'{BRAND.get("gift_text", "מתנה מאת ")}<b>{site}</b></a>')
    return f'<div class="pg">{n:02d} / {total:02d}</div>{gift}'


def head(kicker, title):
    return f'<div><div class="kicker">{e(kicker)}</div><h2>{e(title)}</h2></div>'


def wa_link():
    return f"https://wa.me/{BRAND['whatsapp_number']}?text={quote(BRAND['whatsapp_text'])}"


def s_cover(r):
    c = r["cover"]
    return f'''<section class="center">
  <div class="logo-top">{LOGO}</div>
  <h1>אבחון <span class="acc">AI ואוטומציה</span></h1>
  <p class="sub">הדוח האישי שלכם · הוכן עבור <strong>{e(c["client_name"])}</strong></p>
  <div class="meta">
    <div><div class="lbl">תאריך האבחון</div><div class="val">{e(c["date"])}</div></div>
    <div><div class="lbl">סוג העסק</div><div class="val">{e(c["business_type"])}</div></div>
    <div><div class="lbl">מיקוד עיקרי</div><div class="val">{e(c["focus"])}</div></div>
  </div>{{PG}}
</section>'''


def small_hours(h):
    """Under one hour reads better in minutes than as '0.5 hours'."""
    return f"{round(h * 60)} דק׳"


def summary_hero(s):
    h = s.get("saved_hours", 1)
    if h == 1:
        big, label = "1", "שעה שתוכלו לחסוך בכל שבוע"
    elif h > 1:
        big, label = s["hours_week"], "שעות שתוכלו לחסוך בכל שבוע"
    elif h > 0:
        big, label = small_hours(h), "שתוכלו לחסוך בכל שבוע, כבר בצעד הראשון"
    else:
        big, label = s.get("lost_hours", "0"), "שעות של עבודה ידנית בכל שבוע. נבחר יחד מאיפה להתחיל"
    return f'<div class="hero"><div class="big">{e(big)}</div><div class="hl">{e(label)}</div></div>'


def s_summary(r):
    s = r["summary"]
    return f'''<section>
  {head("היכן אנחנו · לאן אנחנו הולכים", "תקציר מנהלים")}
  <div class="sum">
    <div class="box"><div class="lbl acc">הכאב</div><div class="txt">{e(s["pain"])}</div></div>
    {summary_hero(s)}
    <div class="box"><div class="lbl acc">התוצאה</div><div class="txt">{e(s["outcome"])}</div></div>
    <div class="box"><div class="lbl">מיקוד עיקרי</div><div class="mid">{e(s["focus"])}</div></div>
  </div>{{PG}}
</section>'''


def num(x):
    return f"{x:g}"


def deals_text(d):
    if d == 1:
        return "עסקה אחת"
    return f"{num(d)} עסקאות"


def leads_text(m):
    """How many inquiries get lost, per month, or per year when it is under one a month."""
    lm = m["leads_month"]
    if lm >= 1:
        return "כפנייה אחת בחודש שהולכת לאיבוד" if lm == 1 else f"כ-{num(lm)} פניות בחודש שהולכות לאיבוד"
    ly = m.get("leads_year", round(lm * 12))
    if ly < 1:
        return "פחות מפנייה אחת בשנה שהולכת לאיבוד"
    return "כפנייה אחת בשנה שהולכת לאיבוד" if ly == 1 else f"כ-{num(ly)} פניות בשנה שהולכות לאיבוד"


def close_text(c):
    return "אם אחת מכל 10 נסגרת" if c == 1 else f"אם {num(c)} מכל 10 נסגרות"


def s_loss(r):
    L = r["loss"]
    bars = "".join(f'''<div class="bar"><div class="bt">{e(t["today"])}{' <span class="tag">ניצחון מהיר</span>' if t["quick_win"] else ''}</div>
      <div class="btrack"><div class="bfill{' on' if t["quick_win"] else ''}" style="width:{max(2, round(t["share"] * 100))}%"></div></div>
      <div class="bh">{e(t["hours_week"])} ש׳</div></div>''' for t in L["tasks"])
    m = L.get("missed")
    if m:
        if m.get("headline") == "deals" and m["leads_month"] >= 1:
            big = deals_text(m["deals_month"])
            note = f"בכל חודש, מתוך כ-{num(m['leads_month'])} פניות שהולכות לאיבוד, {close_text(m['close_of_10'])}"
        else:
            big = deals_text(m["deals_month"]) if m.get("headline") == "deals" else money(m["value_month"])
            note = "בחודש. " + leads_text(m) + ", " + close_text(m["close_of_10"])
        opp = f'''<div class="box"><div class="lbl acc">הזדמנויות שמתפספסות</div><div class="big2">{e(big)}</div>
      <div class="note">{e(note)}.</div></div>'''
    else:
        opp = '''<div class="box"><div class="lbl">הזדמנויות שמתפספסות</div><div class="note">לא חושב. חסרים נתוני פניות ושווי לקוח.</div></div>'''
    return f'''<section>
  {head("כמה זה עולה לכם היום", "לאן הולכות השעות")}
  <div class="loss">
    <div class="bars"><div class="lbl">שעות בשבוע, לפי משימה</div>{bars}</div>
    <div class="lsum">
      <div class="hero"><div class="lbl">עבודה ידנית חוזרת</div><div class="big3">{e(L["hours_week"])} ש׳</div><div class="hl">בכל שבוע, על המשימות שתיארתם</div></div>
      <div class="box"><div class="lbl acc">עלות הזמן הזה</div><div class="big2">{money(L["money_month"])}</div><div class="note">בחודש, לפי שווי שעת העבודה</div></div>
      {opp}
    </div>
  </div>{{PG}}
</section>'''


def s_matrix(r):
    m = r["matrix"]
    if m["quick_wins"]:
        qnames = '<div class="qitems">' + "".join(f"<div>{x['no']}. {e(x['fix'])}</div>" for x in m["quick_wins"][:6]) + "</div>"
    else:
        qnames = '<div class="qitems none">אין עדיין משימה כאן</div>'

    def lst(items):
        if not items:
            return '<div class="qitems none">אין משימות כאן</div>'
        return '<div class="qitems">' + "".join(f"<div>· {e(x)}</div>" for x in items) + "</div>"
    return f'''<section>
  {head("היכן נמצא הערך", "מטריצת השפעה–מאמץ")}
  <div class="mx">
    <div class="yax"><span>השפעה גבוהה</span><span>השפעה נמוכה</span></div>
    <div class="quads">
      <div class="q on{' dense' if len(m['quick_wins']) > 4 else ''}"><div class="qt">ניצחונות מהירים</div>{qnames}<div class="qd">השפעה גבוהה, מאמץ נמוך. כאן הדוח הזה מתמקד.</div></div>
      <div class="q"><div class="qt">פרויקטים גדולים</div>{lst(m["big_project"])}<div class="qd">השפעה גבוהה, מאמץ גבוה. שלבו אותם אחרי הניצחונות.</div></div>
      <div class="q"><div class="qt">משימות משלימות</div>{lst(m["fill_in"])}<div class="qd">השפעה נמוכה, מאמץ נמוך. בצעו כשמתאפשר.</div></div>
      <div class="q"><div class="qt">התעלמו מאלה</div>{lst(m["ignore"])}<div class="qd">השפעה נמוכה, מאמץ גבוה. לא שווה את הזמן כרגע.</div></div>
    </div>
    <div class="xax"><span>מאמץ נמוך</span><span>מאמץ</span><span>מאמץ גבוה</span></div>
  </div>{{PG}}
</section>'''


def s_quick(r):
    if not r["quick_wins"]:
        return f'''<section>
  {head("השפעה גבוהה, מאמץ נמוך", "ניצחונות מהירים")}
  <div class="qwl"><div class="qw"><span></span><span>אין עדיין ניצחון מהיר שמתאים לתקציב שבחרתם. המשימות הגדולות מחכות בשלב הבא.</span></div></div>{{PG}}
</section>'''
    rows = "".join(f'''<div class="qw"><span class="no">{x["no"]:02d}</span><span>{e(x["today"])}</span><span class="acc arr">←</span><span>{e(x["solution"])}</span><span class="sv">{e(fmt_week(x["saved_week"]))}</span></div>'''
                   for x in r["quick_wins"])
    return f'''<section>
  {head("השפעה גבוהה, מאמץ נמוך", "ניצחונות מהירים")}
  <div class="qwl"><div class="qwh"><span></span><span>היום</span><span></span><span>במקום זה</span><span>חיסכון</span></div>{rows}</div>{{PG}}
</section>'''


def s_tools(r):
    cards = "".join(f'''<div class="tc"><div class="tn"><span class="acc">{i:02d}</span><span>{e(t["name"])}</span></div>
      <div class="td">{e(t["does"])}</div>
      <div class="kv"><span>עלות</span><span>{e(t["cost"])}</span></div>
      <div class="kv"><span>הקמה</span><span>{e(t["setup"])}</span></div>
      <div class="kv"><span>חיסכון</span><span class="acc">{e(t["saving"])}</span></div></div>'''
                    for i, t in enumerate(r["tools"], 1))
    if not cards:
        cards = '<div class="tc"><div class="td">אין צורך בכלי חדש בשלב הזה.</div></div>'
    rows = 1 if len(r["tools"]) <= 3 else 2
    return f'''<section>
  {head("מערך הכלים", "פתרונות מומלצים")}
  <div class="tg" style="grid-template-rows:repeat({rows},1fr)">{cards}</div>{{PG}}
</section>'''


def s_plan(r):
    days = "".join(f'''<div class="day"><div class="dn">{d["day"]}</div><div class="dl">יום {d["day"]}</div>
      <div class="dt">{e(d["action"])}</div><div class="dtool">כלי · <span class="acc">{e(d["tool"])}</span></div></div>'''
                   for d in r["plan"])
    n = len(r["plan"])
    if not n:
        days = '<div class="day"><div class="dt">נבחר יחד את הצעד הראשון בשיחת ההמשך.</div></div>'
    return f'''<section class="alt">
  {head(r.get("plan_kicker", "מתחילים השבוע"), {0: "הצעד הראשון", 1: "הצעד הראשון", 2: "תוכנית היומיים הראשונים"}.get(n, f"תוכנית {n} הימים הראשונים"))}
  <div class="days" style="grid-template-columns:repeat({max(n,1)},1fr)">{days}</div>{{PG}}
</section>'''


def s_next(r):
    items = "".join(f'''<div class="np"><div class="npn">{i:02d}</div><div class="npt">{e(x["title"])}</div><div class="nptool">{e(x["tools"])}</div></div>'''
                    for i, x in enumerate(r["next_phase"], 1))
    if not items:
        items = '<div class="np"><div class="npt">אין כרגע פרויקטים גדולים. קודם ממצים את הניצחונות המהירים.</div></div>'
    return f'''<section>
  {head("השלב הבא", "מה בא אחרי הניצחונות המהירים")}
  <div class="nps">{items}</div>{{PG}}
</section>'''


def recover_line(r):
    m = r.get("loss", {}).get("missed")
    if not m or not m["recoverable_month"]:
        return ""
    goal = " לפי היעד שלכם" if m.get("recover_cap") == "goal" else ""
    if m.get("headline") == "deals":  # a big ₪ number next to a small net looks like a promise; talk in deals
        d = m.get("recoverable_deals_month", 0)
        if d >= 1:
            amount = f"{deals_text(round(d, 1))} בחודש"
        else:
            y = round(d * 12)
            amount = "עסקה אחת בשנה" if y <= 1 else f"{y} עסקאות בשנה"
        return f'<div class="plus">ועוד כ-{amount} (הערכה{goal}) מפניות שלא ילכו לאיבוד</div>'
    return f'<div class="plus">ועוד כ-{money(m["recoverable_month"])} בחודש (הערכה{goal}) מפניות שלא ילכו לאיבוד</div>'


def rates_line(m):
    used = set(m.get("rates_used", []))
    parts = []
    if "owner" in used:
        parts.append(f"₪{m['hourly_owner']:g} לשעה שלך")
    if used & {"employee", "several"}:
        parts.append(f"₪{m['hourly_employee']:g} לשעת עובד")
    return ("לפי " + " ו-".join(parts) + ".") if parts else ""


def tool_note(m):
    n, paid = m["tool_count"], m["paid_tool_count"]
    if n == 0:
        return "אין כלים חדשים בשלב הזה"
    if paid == n:
        return "כלי אחד בתשלום" if n == 1 else f"על פני {n} כלים"
    if paid == 0:
        return "כלי אחד, בלי עלות נוספת" if n == 1 else f"{n} כלים, כולם בלי עלות נוספת"
    return f"{'כלי אחד' if paid == 1 else f'{paid} כלים'} בתשלום מתוך {n}"


def value_line(m):
    if m["tool_cost_monthly"]:
        return f"שווי הזמן שנחסך ({money(m['value_monthly'])}) פחות עלות הכלים ({money(m['tool_cost_monthly'])}), לחודש."
    return f"שווי הזמן שנחסך בחודש. הכלים בלי עלות נוספת."


def s_impact(r):
    m = r["impact"]
    h = m.get("saved_hours", 1)
    if m.get("quick_win_count", 1) == 0:
        hero = '''<div class="hero"><div class="lbl">החזר חודשי נטו</div><div class="huge">—</div>
      <div class="hl">נחשב אותו יחד אחרי שנבחר את הצעד הראשון בשיחת ההמשך.</div></div>'''
    else:
        hero = f'''<div class="hero"><div class="lbl">החזר חודשי נטו</div><div class="huge">{money(m["net_monthly"])}</div>
      <div class="hl">{e(value_line(m))}</div>
      <div class="hl2">{e(rates_line(m))}</div>{recover_line(r)}</div>'''
    hours = f'{e(m["hours_week"])} ש׳' if h >= 1 else (small_hours(h) if h > 0 else "—")
    cost = money(m["tool_cost_monthly"]) if m["tool_cost_monthly"] else ("חינם" if m["tool_count"] else "—")
    return f'''<section>
  {head("השורה התחתונה", "השפעה כלכלית")}
  <div class="imp">
    {hero}
    <div class="box"><div class="lbl">זמן שנחסך שבועית</div><div class="big2">{hours}</div><div class="note">מהניצחונות המהירים בלבד</div></div>
    <div class="box"><div class="lbl">עלות כלים חודשית כוללת</div><div class="big2">{cost}</div><div class="note">{tool_note(m)}</div></div>
  </div>{{PG}}
</section>'''


def s_steps(r):
    steps = "".join(f'''<div class="st"><div class="stn">{i}</div><div><div class="stt">{e(s["title"])}</div><div class="std">{e(s["text"])}</div></div></div>'''
                    for i, s in enumerate(r["next_steps"], 1))
    b = BRAND
    return f'''<section class="alt">
  {head("יוצאים לדרך", "הצעדים הבאים שלכם")}
  <div class="steps">{steps}
    <a class="cta" href="{e(wa_link())}" target="_blank" rel="noopener">{e(b["cta"])} <span>←</span></a>
  </div>
  <div class="brand">
    <div class="blogo">{LOGO}</div>
    <div class="bname">{e(b["name"])}</div>
    <div class="bc"><a href="https://{e(b["site"])}">{e(b["site"])}</a><a href="mailto:{e(b["email"])}">{e(b["email"])}</a><a href="{e(wa_link())}">{e(b["phone_display"])} · וואטסאפ</a></div>
  </div>{{PG}}
</section>'''


def render(report):
    slides = [s_cover, s_summary, s_loss, s_matrix, s_quick, s_tools, s_plan, s_next, s_impact, s_steps]
    body = "\n".join(f(report).replace("{PG}", page(i, len(slides))) for i, f in enumerate(slides, 1))
    title = f'אבחון AI ואוטומציה · {report["cover"]["client_name"]}'
    return SHELL.replace("{{TITLE}}", e(title)).replace("{{SLIDES}}", body)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    report = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    Path(sys.argv[2]).write_text(render(report), encoding="utf-8")
    print("wrote", sys.argv[2])


if __name__ == "__main__":
    main()
