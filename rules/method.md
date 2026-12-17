# Method: how a diagnostic becomes a report

The work is split in two on purpose.

- **The model (inference)** reads the client's words and makes judgement calls: which known pattern each task matches, how to say the pain and the goal in one sentence, and what to add to the next phase.
- **The scripts (deterministic)** do every number, every ranking and every placement. The same answers and the same analysis always give the same report.

Never type a number into a report yourself. If a number looks wrong, fix the input (answers or analysis) and run the scripts again.

## 1. What the model writes: `analysis.json`

```json
{
  "client": {
    "name": "נועה",
    "business_name": "סטודיו נועה לעיצוב פנים",
    "business_type_short": "סטודיו לעיצוב פנים",
    "focus": "sales"
  },
  "pain": "one sentence, max 140 characters",
  "outcome": "one sentence, max 140 characters",
  "priority_refs": [2],
  "tasks": [
    {"ref": 1, "pattern": "lead_capture", "today": "max 60 characters"}
  ],
  "next_phase": [{"title": "max 70 characters", "tools": "HubSpot + Zapier"}]
}
```

### Field rules

| Field | Rule |
|---|---|
| `client.focus` | Start from the client's `focus_area` answer, then check it against the main pain (the `priority_refs` tasks; each pattern has an `area`). If the client's word does not describe that pain (they chose marketing, but the pain is missed calls and bookings), use the priority tasks' area and tell the operator why. If it still fits (an accounting office whose pain is month-end bookkeeping is finance), keep it. `compute.py` warns when the two differ, so you check. |
| `client.name`, `client.business_name` | Copy from `client_name` and `business_name`. The cover shows the business name. |
| `client.business_type_short` | 2 to 4 words, max 40 characters. No marketing words. |
| `pain` | Join `biggest_time_sink` and `stop_doing` into one plain sentence. Use the client's own words and numbers. Say what it costs (time, leads, money), not feelings. |
| `outcome` | Turn `goal_90_days` into a result the quick wins can deliver. Say what changes, not which tool. |
| `priority_refs` | Up to 2 `ref`s: the task that matches `stop_doing`, and the task that matches `biggest_time_sink`. Leave out what does not match. These tasks get +1 impact, and if their pattern has base effort ≤ 3 their effort stays at 2 or less. |
| `tasks[]` | One entry for **every** answered task, in any order. `ref` is the task's 1-based position in `answers.tasks`. |
| `tasks[].pattern` | The id from `rules/task-patterns.json` that matches the task best. See section 2. |
| `tasks[].today` | The task as the client does it today, short, in Hebrew, in third person or neutral. Max 60 characters. |
| `tasks[].fix` | The fix in a few words, max 30 characters. The impact–effort matrix shows it. Leave it out to use the pattern's `fix`. Required with `custom`, and when you change `solution`. |
| `tasks[].solution`, `first_step`, `tools` | Optional. Leave them out to use the pattern's text. Set them when the stock text or tool does not fit: the client already uses another tool (Make, not Zapier), the sector needs other words (a clinic says "מטופל", not "לקוח"), or privacy rules out a tool (see below). Tools must be ids from `rules/tools.json`. |
| `tasks[].tools` | Optional. Change the pattern's tools only for a reason (budget, a tool they have). The pattern's `solution` and `first_step` describe what its own tool does, so when you change `tools` you must also write `solution`, `first_step` and `fix` for the new tool. Never promise what the new tool cannot do: free WhatsApp Business sends ready messages by hand, it does not send reminders by itself. |
| `tasks[].automation_rate` | Optional, above 0 and up to 1. Lowers the pattern's share of time saved when your solution is less automatic, for example 0.6 for a ready message sent by hand in place of an automatic reminder. |
| `tasks[].defer` | Optional, `true` or `false`. Set it when a task can only be automated with sensitive data (see below). The task skips the matrix and the quick wins, and goes first in the next phase with "(אחרי בדיקת פרטיות)". |
| `tasks[].leads` | Optional, `true` or `false`. Says whether fixing this task wins back lost inquiries. The default is true for `lead_capture`, `lead_followup`, `quotes` and `missed_calls`, false for the rest. Set `true` when another pattern clearly answers new inquiries for this client. |
| `goal_deals_month` | Optional. The extra deals a month the client wants, from `goal_90_days`, using the client's own period ("4-5 more weddings next season", with a 6-month season, is about 0.75). Do not stretch it. It caps what the impact slide shows as recoverable. |
| `next_phase` | 0 to 3 ideas for later. The script puts the client's own big projects first, and uses these only to fill empty places. Do not repeat a task here: an idea that repeats a task already in the next phase (same words, or `ref` set to that task) is left out with a warning. Base them on `goal_90_days` and `ai_experience`. |

### Writing rules (all Hebrew text)

- Short, plain sentences. One idea per sentence.
- Use the client's words. Do not add facts the client did not give.
- No hype words ("מהפכני", "קסם", "חכם במיוחד"). No promises of exact results.
- Do not use "לדוגמה:". Every field is real content.

### Sensitive data

Health, legal and financial client data needs care.
- Do not suggest recording or transcribing sessions with patients or clients (`fireflies`) unless the client says they already do it with consent.
- For notes about patients or clients, prefer templates (`service_summaries`) over sending the details to a public AI tool, and say "בלי פרטים מזהים" in the solution.
- If a task can only be automated with sensitive data, set `defer: true` on it. Do not use `custom` to hide it.

## 2. Choosing a pattern

1. Read the task name and its answers (`repetitive`, `data_location`).
2. Pick the pattern whose `label` describes the same work. The tool the client mentions does not matter; the work does.
3. If two patterns fit, pick the one whose **solution** would really solve this task, then the one with the narrower label. Examples: chasing quotes → `lead_followup`; collecting receipts or forms from clients → `document_collection`; a summary or plan after a treatment → `service_summaries`; reminders before appointments → `appointment_reminders`.
4. If nothing fits, use `custom`, and then you must write `solution`, `first_step` and `fix` yourself. Leave `tools` empty or pick from the catalog.
5. Never invent a pattern id or a tool id. `validate.py` rejects them.

## 3. What the scripts compute (`compute.py`)

Inputs per task: `times_per_week` (total for the business), `minutes_each`, `people` (people in each session, default 1), `who` (owner, employee or several), `repetitive`, `data_location`, `error_cost`. Inputs per client: `tech_comfort`, `ai_experience`, `role`, `team_size`, `hourly_value_ils`, `employee_hourly_ils`, `monthly_tool_budget_ils`, `tools_in_use`.

| Step | Rule |
|---|---|
| Hours per week | `times_per_week × minutes_each × people ÷ 60` |
| Fit | `repetitive`: yes = 1.0, partly = 0.6, no = 0.25 |
| Hours saved | `hours × pattern.automation_rate × fit` |
| Impact (1–5) | saved < 0.5 → 1; < 1 → 2; < 2 → 3; < 4 → 4; else 5. `error_cost` high adds 1. A priority task adds 1. Max 5. |
| Effort (1–5) | `pattern.base_effort`; tech comfort 1–2 adds 1, 4–5 takes 1 off; data on paper or in someone's head adds 1 (low comfort and paper data together add 1, not 2); all the task's tools already owned takes 1 off; no AI experience and an AI tool adds 1. A priority task whose pattern has base effort ≤ 3 is capped at 2 (the client's motivation makes it easier). Kept in 1–5. |
| Quadrant | Impact ≥ 3 and effort ≤ 2 → quick win. Impact ≥ 3 and effort ≥ 3 → big project. Impact ≤ 2 and effort ≤ 2 → fill-in. Else → ignore. |
| At least 2 quick wins | If fewer than 2, the fill-ins with the most hours saved are promoted. After the budget step, if there are still fewer than 2, tasks whose new tools fit what is left of the budget are promoted: fill-ins first, then any other task with effort ≤ 4, most hours saved first. If there are still fewer than 2, `compute.py` warns, and the slides show plain empty states. |
| Quick wins | Sorted by hours saved, max 6. |
| Tools | The tools of the quick wins, in order, max 6. A tool the client already uses (or an equivalent, like Excel for Google Sheets) costs 0. A task's saving is split evenly across its tools. Per-seat tools cost per user when `who` is several (seats from `team_size`: 1 → 1, 2-5 → 2, bigger → 5). |
| Budget | While tool cost > budget, drop the paid tool with the lowest saving per shekel. A quick win that loses **any** of its tools moves to the next phase. |
| Hourly value | Owner tasks: `hourly_value_ils`, else by role (owner 150, manager 120, employee 80). Employee tasks: `employee_hourly_ils`, else 80. Several: the employee rate. The impact slide shows only the rates the quick wins used. |
| Money | Each quick win's saving is rounded to 0.5 h. Monthly value = Σ saving × 4.33 × its hourly value, rounded to ₪50. Net = value − tool cost, exactly. |
| First-days plan | Quick wins by lowest effort, then most hours saved. First 4. Each day is the task's `first_step`. |
| Next phase | Deferred tasks, then big projects by hours saved, then quick wins moved for budget, then `analysis.next_phase`. Max 3. |
| Loss today | Hours on all the tasks the client listed, and their cost per month (hours × 4.33 × hourly value). Bars show the 6 biggest tasks. |
| Missed opportunity | Only if `opportunity` has inquiries, missed share and deal value. Missed leads = inquiries × share (5%, 17.5%, 37.5%, 60%) × 0.5 (a late answer does not always lose the lead). Value = missed leads × close rate (`close_of_10`, default 2 of 10) × deal value. Under one lost lead a month is shown per year. If a quick win wins back leads (see `tasks[].leads`), the recoverable money is 30% of the missed value, but at most `goal_deals_month × deal value`, or without a goal at most 3× the monthly value of the quick wins. It shows on the impact slide. When the missed value is over 10× the time cost, the loss slide shows deals a month instead of shekels, and the impact slide shows the recoverable part as deals too (per year when under one a month). The close rate is shown as the client gave it, and deals and ₪ are worked out from the lead count the slide shows, so the slide adds up. |
| Tasks with 0 time | Something the client wants to do but does not do yet (like asking for reviews). Keep it in `answers.tasks` with `minutes_each: 0`. It skips the matrix and goes to the next phase. Fill its other fields with your best guess; they do not change any number. |
| Next steps | Step 1 is always "go over the report"; its text follows the number of quick wins (none, one, 2–3, 4+). Step 2 is a free follow-up call, or "share with the decision maker" when `decision_maker` is no. |

## 4. After compute: read the warnings

`compute.py` prints `WARNING:` lines and saves them in `report.json > notes.warnings`. For each one:

- **Task ≥ 10 h/week.** Confirm the numbers with the operator. Check that `times_per_week` is the total and not per person.
- **Tools dropped for budget.** Read `pain` and `outcome` again. If they promise something a dropped tool did, rewrite them and run compute again.
- **Value is more than 30× the tool cost, or one task gives most of the value (3+ quick wins).** Check once that the task's pattern really solves it. If you are not sure, pick a pattern with a lower automation rate or `custom`. After that check, the warning is handled even if it still prints. A modest, true number sells better than a huge one.
- **A priority task is not a quick win.** Check its pattern. Make sure `outcome` does not promise it. It already shows on the next-phase slide, so you do not need to mention it anywhere else.
- **Missed opportunity over 10× the time cost.** Confirm inquiries per month and deal value. Deal value is often given per year; make sure that is what the client meant.
- **Fewer than 2 quick wins after the budget.** Look for a free tool for the client's main pain (WhatsApp Business, Google Sheets, Tally). With a low budget, prefer free tools in `tasks[].tools`. Otherwise tell the operator to talk budget with the client.
- **Focus does not match the priority tasks.** Check that the focus word describes the client's main pain. If it does not, set `client.focus` to the area of the priority tasks. If it does, the warning is handled.
- **Negative net.** The report still renders. Tell the operator.

Even with no warnings, read `pain` and `outcome` once more next to `quick_wins`. The outcome must describe what the quick wins deliver.

## 5. Missing or unclear answers

- If the client has a peak season, say so in `pain` (for example "בקיץ חצי מהפניות נופלות"). The numbers still use a normal month.
- Inquiries and deal value must be for a normal month and an average job. If the client gives a peak-season number or only the biggest job type, ask for the normal number.

- If the answer is clear from other answers (team size from "3 therapists and a secretary"), fill it and tell the operator what you assumed.
- If a task's hours or frequency are missing, ask. Do not guess them.
- Hourly rates may stay empty. The defaults apply, and the report shows them as an estimate.
- `answers.date` (YYYY-MM-DD) is optional. It sets the cover date; without it, today is used.
- With a budget of ₪100 or less, prefer free tools (`whatsapp_business`, `google_sheets`, `tally`, `hubspot`) when they do the work.
- If no tool in the catalog fits a task, use pattern `custom` with empty `tools`, and name the kind of tool in `solution` (for example "OCR בתוכנת הנהלת החשבונות שלכם"). Do not force a catalog tool that does other work.
- Tools in use that are not in the catalog stay in `tools_in_use` as plain words. `validate.py` prints a NOTE for them.
