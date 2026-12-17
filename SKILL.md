---
name: ai-automation-self-diagnostic
description: Runs the YALLADOLESS "AI & automation self diagnostic" for a small business. Use it to interview a client in Hebrew, or to take a filled questionnaire, and produce their personal 10-slide report (hours and money lost today, missed leads, quick wins, tools, first-days plan, next projects, monthly ROI) as an HTML deck.
---

# AI & automation self diagnostic

The client answers about 29 short questions about their business and 3 to 8 repeating tasks. You match each task to a known pattern and write a few sentences. Python scripts do all the math and build a 10-slide Hebrew report.

## Files

| Path | What it is |
|---|---|
| `questionnaire/questions.json` | The questions, with ids, types and which report field each one feeds |
| `questionnaire/questions.md` | The same questions as a printable Hebrew form |
| `rules/method.md` | **Read this first.** What you decide, what the scripts decide, and the exact formulas |
| `rules/task-patterns.json` | Known repeating tasks, with automation rate, effort, tools and first step |
| `rules/tools.json` | Tool catalog with monthly price and setup time |
| `scripts/validate.py` | Checks `answers.json` and `analysis.json` |
| `scripts/compute.py` | Turns answers + analysis into `report.json` |
| `scripts/render.py` | Turns `report.json` into the HTML report |
| `templates/` | Report shell and brand details |
| `examples/` | Filled examples to copy from |

## Steps

1. **Get the answers.**
   - If the client is in the chat, interview them in Hebrew, in plural ("אתם"). Aim for about 8 messages:
     1. Business: name, what it does, team, role, tools, comfort with tech and AI.
     2. Pain: biggest time sink, what to stop tomorrow, 90-day goal, focus area.
     3. Leads: inquiries in a normal month, how many miss a timely answer, average job value, how many of 10 close.
     4. Task list: ask only for the names of 3 to 8 repeating tasks. Help them ("מה אתם עושים כל יום שוב ושוב?"). Tasks they want to do but don't yet count too.
     5. Numbers for all tasks at once: send one short table to fill, with the option words written out (how often a week in total, minutes each time, who, same way every time? כן/חלקית/לא, where the info is, what a mistake costs).
     6. Budget, hourly values, who decides, when to start.
     7. A short summary of tasks and numbers. Ask them to confirm.
   - If they ask why a question matters, say in one sentence which part of the report it feeds (`feeds` in questions.json).
   - Approximate numbers are fine. For a range, use the middle.
   - If you got a filled form or call notes, map them to the `answers.json` shape (see `examples/*/answers.json`). Use the option ids (`yes`, `partly`, `system`, …), not the Hebrew labels. For missing answers, follow section 5 of `rules/method.md`.
   - Save it as `answers.json`.
2. **Read `rules/method.md`.** Then write `analysis.json`: client details, the pain and outcome sentences, one pattern per task, and up to 3 next-phase ideas. Name the specific software in every solution, so the client knows what to use. When you write your own `solution`, also write a short `fix` (max 30 characters): the matrix shows the fix, not the problem.
3. **Validate.** `python3 scripts/validate.py answers.json analysis.json`. Fix every error and run it again.
4. **Compute.** `python3 scripts/compute.py answers.json analysis.json report.json`.
5. **Read the warnings** that compute prints, and handle each one as section 4 of `rules/method.md` says. If you change the analysis, run steps 3 and 4 again. Tell the operator what you assumed and what you changed.
6. **Render.** `python3 scripts/render.py report.json report.html`. Give the HTML to the operator. It opens in any browser; print to PDF for one slide per page.

Never edit numbers in `report.json` or the HTML by hand. Change the inputs and run steps 3 to 6 again.

## Tests

`python3 tests/run_tests.py` runs the rule tests and builds every example. Run it after any change to the rules or scripts.

## Before you send a report

Prices in `rules/tools.json` are approximate and dated (`prices_checked`). Check them if they are older than 3 months.

---

## About

Made by **YALLADOLESS** · Carmi

- Site: [yalladoless.com](https://yalladoless.com)
- Email: [carmi@yalladoless.com](mailto:carmi@yalladoless.com)
- Phone: 054-221-0906
- WhatsApp: [https://wa.me/972542210906](https://wa.me/972542210906?text=%D7%94%D7%99%D7%99%20%D7%9B%D7%A8%D7%9E%D7%99%2C%20%D7%94%D7%92%D7%A2%D7%AA%D7%99%20%D7%90%D7%9C%D7%99%D7%9A%20%D7%9E%D7%94%D7%90%D7%91%D7%97%D7%95%D7%9F%20%D7%A9%D7%9C%D7%9A) ("היי כרמי, הגעתי אליך מהאבחון שלך")
