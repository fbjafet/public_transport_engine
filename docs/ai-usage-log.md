# AI-usage log: [Multimodal Public Transit Disruption & Passenger Notification Engine]

This log is a graded part of CA2. It feeds the AI Fluency declaration (Delegation, Description, Discernment, Diligence). Add an entry every time AI does something meaningful for your project, including the times it got things wrong. Paste prompts **exactly** as you typed them.

## Tools I used

| Tool   | Version or plan | What I used it for            |
| ------ | --------------- | ----------------------------- |
| Gemini | Paid / Pro      | Data model, schema            |
| Gemini | Free            | Check tasks created by Gemini |

## Log entries

Copy the block below for each entry.

---

### Entry [1]: [Generate the original schema]

- **Date:** [2026-12-01]
- **Tool:** [Gemini, Neon, Medium]
- **Task (why I used AI here):** [Using my already built data model containing my database rules, I turned to the AI agent to help create the database itself]
- **Prompt (verbatim):**

  ```text
	Read docs/data-model.md and AGENTS.md. Create ONE file, schema/001_initial.sql, that builds exactly the tables, fields and rules in docs/data-model.md, using SQLite syntax. 
	Do not change any other file. Do not add tables or fields I did not list. After the file, explain each constraint in one line of plain English, then list any decision you made that I did not specify.
  ```

- **What it produced:** [001_initial.sql with five tables: routes, stops, trips, disruptions_events, service_alerts]
- **Decision:** Accepted
- **Why:** [All the output created on 001_initial.sql were exactly what I asked for, nothing was added, and the changes made just improved the database.
- **What I checked:** [Read line by line comparing data-model.md with 001_initial.sql]
- **Decisions the AI made that I did not specify:** [**Included `PRAGMA foreign_keys = ON;` at the top of the file:** Even though `AGENTS.md` specifies running this in `get_connection()`, adding it to the migration script ensures foreign key checks are active if you ever run `001_initial.sql` directly in the SQLite CLI. / **Used `CREATE TABLE` (rather than `CREATE TABLE IF NOT EXISTS`):** Because numbered migration files are meant to run once in order, `CREATE TABLE` surfaces an immediate error if the initial migration is accidentally applied twice. / **Used lowercase table names (`routes`, `stops`, `trips`, `disruption_events`, `service_alerts`):** Matched the entity list and relationships in `data-model.md` rather than the capitalised section headings (`[Routes]`, `[Stops]`, `[Trips]`). / **Used inline `REFERENCES` constraints instead of table-level `FOREIGN KEY` lines:** Both behave identically in SQLite, and keeping `REFERENCES` on the column's own line allowed a single inline comment on every rule line as you requested. / **Kept date/time columns as plain `TEXT` without a `YYYY-MM-DD`-only `CHECK` rule:** Your prompt mentioned `YYYY-MM-DD`, while `data-model.md` and `AGENTS.md` define `scheduled_departure`, `created_at`, `resolved_at`, and `published_at` as ISO-8601 timestamps (`YYYY-MM-DD HH:MM:SS`, including `DEFAULT CURRENT_TIMESTAMP`), so I did not add a `CHECK` constraint that would reject the time portion. / **Did not add extra indexes:** No `CREATE INDEX` statements were listed in `data-model.md`, so none were added.]
- **Commit:** [$ git commit -m "Add initial schema from data model"]

---

### Entry [N]: [short title]

- **Date:** [YYYY-MM-DD]
- **Tool:** [tool and model, if shown]
- **Task (why I used AI here):** [what you delegated, and why you chose AI for it]
- **Prompt (verbatim):**

  ```text
  [paste the exact prompt]
  ```

- **What it produced:** [files changed or created, in one or two lines]
- **Decision:** Accepted / Modified / Rejected
- **Why:** [what made you accept, change or throw it away]
- **What I checked:** [how you verified it: read it field by field, ran tools/check_db.py, ran the tests, restarted the app ...]
- **Decisions the AI made that I did not specify:** [paste the answer to prompt 05, or "none"]
- **Commit:** [the commit message or hash where this landed]

---

### Entry [N]: [short title]

- **Date:** [YYYY-MM-DD]
- **Tool:** [tool and model, if shown]
- **Task (why I used AI here):** [what you delegated, and why you chose AI for it]
- **Prompt (verbatim):**

  ```text
  [paste the exact prompt]
  ```

- **What it produced:** [files changed or created, in one or two lines]
- **Decision:** Accepted / Modified / Rejected
- **Why:** [what made you accept, change or throw it away]
- **What I checked:** [how you verified it: read it field by field, ran tools/check_db.py, ran the tests, restarted the app ...]
- **Decisions the AI made that I did not specify:** [paste the answer to prompt 05, or "none"]
- **Commit:** [the commit message or hash where this landed]

---
### Entry [N]: [short title]

- **Date:** [YYYY-MM-DD]
- **Tool:** [tool and model, if shown]
- **Task (why I used AI here):** [what you delegated, and why you chose AI for it]
- **Prompt (verbatim):**

  ```text
  [paste the exact prompt]
  ```

- **What it produced:** [files changed or created, in one or two lines]
- **Decision:** Accepted / Modified / Rejected
- **Why:** [what made you accept, change or throw it away]
- **What I checked:** [how you verified it: read it field by field, ran tools/check_db.py, ran the tests, restarted the app ...]
- **Decisions the AI made that I did not specify:** [paste the answer to prompt 05, or "none"]
- **Commit:** [the commit message or hash where this landed]

---
### Entry [N]: [short title]

- **Date:** [YYYY-MM-DD]
- **Tool:** [tool and model, if shown]
- **Task (why I used AI here):** [what you delegated, and why you chose AI for it]
- **Prompt (verbatim):**

  ```text
  [paste the exact prompt]
  ```

- **What it produced:** [files changed or created, in one or two lines]
- **Decision:** Accepted / Modified / Rejected
- **Why:** [what made you accept, change or throw it away]
- **What I checked:** [how you verified it: read it field by field, ran tools/check_db.py, ran the tests, restarted the app ...]
- **Decisions the AI made that I did not specify:** [paste the answer to prompt 05, or "none"]
- **Commit:** [the commit message or hash where this landed]

---
