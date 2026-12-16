# אבחון AI ואוטומציה · AI & Automation Self Diagnostic

A Claude skill by **YALLADOLESS**. A small business answers about 29 questions. Claude matches their repeating tasks to known automation patterns, and Python scripts turn that into a personal 10-slide Hebrew report: where their hours and money go today, the leads they miss, quick wins, an impact–effort matrix, recommended tools with prices in ₪, a first-days plan and the monthly return.

## How it works

The work is split on purpose:

- **The model** reads the client's words and makes the judgement calls: which pattern fits each task, and how to say the pain and the goal.
- **The scripts** do every number, ranking and placement. The same inputs always give the same report.

```
answers.json ──┐
               ├─ validate.py ─ compute.py ─► report.json ─ render.py ─► report.html
analysis.json ─┘   (the model writes analysis.json from the answers)
```

## Use it

1. Add this folder as a skill in Claude (or point Claude at `SKILL.md`).
2. Ask Claude to run the diagnostic with a client, or give it a filled form.
3. Open the HTML report in a browser. Print to PDF for one slide per page.

Run the scripts yourself:

```bash
python3 scripts/validate.py examples/studio/answers.json examples/studio/analysis.json
python3 scripts/compute.py  examples/studio/answers.json examples/studio/analysis.json report.json
python3 scripts/render.py   report.json report.html
python3 tests/run_tests.py
```

Python 3.9+ only. No packages to install.

## What is inside

| Path | What it is |
|---|---|
| `SKILL.md` | Instructions for Claude |
| `questionnaire/` | The questions (`questions.json`) and a printable Hebrew form (`questions.md`) |
| `rules/` | The method, task patterns and tool catalog |
| `scripts/` | Validate, compute, render, and rebuild the form |
| `templates/`, `assets/` | Report design and brand |
| `examples/` | Three made-up clients, with reports |
| `tests/` | Rule tests and example builds |

Tool prices in `rules/tools.json` are approximate. The date they were checked is in the file.

## Contact

**YALLADOLESS** · Carmi

- [yalladoless.com](https://yalladoless.com)
- [carmi@yalladoless.com](mailto:carmi@yalladoless.com)
- 054-221-0906 · [WhatsApp](https://wa.me/972542210906?text=%D7%94%D7%99%D7%99%20%D7%9B%D7%A8%D7%9E%D7%99%2C%20%D7%94%D7%92%D7%A2%D7%AA%D7%99%20%D7%90%D7%9C%D7%99%D7%9A%20%D7%9E%D7%94%D7%90%D7%91%D7%97%D7%95%D7%9F%20%D7%A9%D7%9C%D7%9A)
