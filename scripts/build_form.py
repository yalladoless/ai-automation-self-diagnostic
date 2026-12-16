#!/usr/bin/env python3
"""Rebuild questionnaire/questions.md (the printable Hebrew form) from questions.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    q = json.loads((ROOT / "questionnaire/questions.json").read_text(encoding="utf-8"))
    tools = json.loads((ROOT / "rules/tools.json").read_text(encoding="utf-8"))["tools"]
    out = ["# אבחון עצמי: AI ואוטומציה בעסק", "", q["intro"], ""]
    n = 0
    for s in q["sections"]:
        out += [f"## {s['title']}", ""]
        if s.get("intro"):
            out += [s["intro"], ""]
        if s["id"] == "tasks":
            out += ["**משימה 1** (חזרו על השאלות לכל משימה, עד 8)", ""]
        for x in s["questions"]:
            n += 1
            line = f"{n}. {x['label']}" + ("" if x.get("required") else " (לא חובה)")
            out.append(line)
            if x.get("option_labels"):
                out.append("   " + " / ".join(f"☐ {o}" for o in x["option_labels"]))
            elif x["type"] == "select":
                out.append("   " + " / ".join(f"☐ {o}" for o in x["options"]))
            elif x["type"] == "scale":
                out.append("   ☐ 1  ☐ 2  ☐ 3  ☐ 4  ☐ 5")
            elif x["type"] == "multiselect":
                out.append("   " + " / ".join(f"☐ {t['name']}" for t in tools) + " / ☐ אחר: ______")
            if x.get("example"):
                out.append(f"   _לדוגמה: {x['example']}_")
            if x.get("help"):
                out.append(f"   _{x['help']}_")
        out.append("")
    out += ["---", "", "תודה! הדוח האישי שלכם יגיע אליכם בקרוב."]
    (ROOT / "questionnaire/questions.md").write_text("\n".join(out), encoding="utf-8")
    print(n, "questions")


if __name__ == "__main__":
    main()
