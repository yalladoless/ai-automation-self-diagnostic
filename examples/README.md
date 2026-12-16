# Examples

Each folder has the client's `answers.json`, the model's `analysis.json`, and the outputs `report.json` and `report.html` (rebuilt by `tests/run_tests.py`). All clients are made up.

| Folder | Client | What it shows |
|---|---|---|
| `studio` | Interior design studio, owner-led | A clean run: owner and employee tasks, a priority task, tools the client already has |
| `clinic` | Physiotherapy clinic, 3 therapists and a secretary | Sector wording ("מטופל"), sensitive data, a task done by several people (per-seat pricing) |
| `accounting` | 2-person accounting office, ₪100 budget, partner decides | A tight budget: Zapier dropped, a priority task moved to the next phase, a `custom` task with no catalog tool, and the warnings the operator must read |
| `ac-installer` | AC installer, 4 technicians, busy summer | A full live interview (`transcript.md`, 9 messages), missed-lead value, a task they don't do yet, the owner's priority made a quick win |
