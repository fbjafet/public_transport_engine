# Project rules for AI coding agents

This file tells any AI coding agent (Cursor, GitHub Copilot, Gemini CLI, Claude Code and others) how to work on this project. Read it before making changes, and follow it every time.

## About this project

- **What the app does, in one or two sentences:** A dispatcher dashboard that monitors operations, detects route disruptions, and automates multi-channel passenger alerts (web, SMS).
- **The main things (entities) the app stores:** route, stop, trip, disruption event, service alert
- **How they connect:** One **route** (`routes`) has many **trips** (`trips`). Each trip belongs to exactly one route (`trips.route_id` -> `routes.id`). One **route** (`routes`) has many **disruption events** (`disruption_events`). Each disruption event belongs to exactly one route (`disruption_events.route_id` -> `routes.id`). One **stop** (`stops`) can be linked to many **disruption events** (`disruption_events`). Each disruption event optionally references at most one affected stop (`disruption_events.affected_stop_id` -> `stops.id`). One **trip** (`trips`) can be linked to many **disruption events** (`disruption_events`). Each disruption event optionally references at most one affected trip (`disruption_events.affected_trip_id` -> `trips.id`). One **disruption event** (`disruption_events`) has many **service alerts** (`service_alerts`). Each service alert belongs to exactly one disruption event (`service_alerts.disruption_id` -> `disruption_events.id`).
- **The full data model lives in:** `docs/data-model.md`. Treat it as the source of truth. If the code and that file disagree, stop and ask me.

### Decisions I have made

| Decision                                                                                                                       | What I chose                | Why                                                                                                                                                                |
| ------------------------------------------------------------------------------------------------------------------------------ | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| If someone deletes a [route] that still has [trips] or [disruptions events]                                                    | [RESTRICT]                  | [A trip cannot exist without a route attached, so connected trips and disruption events must be handled first rather than deleting the route out from under them.] |
| [If someone deletes a [disruption_event] that still has [service_alerts]]                                                      | [RESTRICT]                  | While a service alert is live, it has to be attached to a disruption event.]                                                                                       |
| If someone deletes a [stop] that still has [disruptions events]                                                                | [RESTRICT]                  | [A stop is an unchangeable number that will always be active and cannot be deleted.]                                                                               |
| If someone deletes a [trip] that still has [trips] or [disruptions events]                                                     | [SET NULL]                  | [A trip can be cleared from a disruption event without losing the disruption event itself.]                                                                        |
| Choose PRIMARY KEY to PRIMARY KEY AUTOINCREMENT on id                                                                          | [PRIMARY KEY AUTOINCREMENT] | To match rules of database                                                                                                                                         |
| `latitude` and `longitude` to `REAL`                                                                                           | REAL                        | To match rules of SQLite of storing data                                                                                                                           |
| `has_digital_signage` to `INTEGER` using `0` (false) and `1` (true)                                                            | INTEGER                     | To match rules of SQLite of storing data                                                                                                                           |
| `scheduled_departure`, `created_at`, `resolved_at`, and `published_at` to `TEXT` formatted as ISO-8601 (`YYYY-MM-DD HH:MM:SS`) | TEXT                        | To match rules of SQLite of storing data                                                                                                                           |
| Added `delay_minutes >= 0`                                                                                                     |                             | So a trip cannot have a negative delay                                                                                                                             |
| Added valid geographic coordinate bounds for `latitude` (`-90.0` to `90.0`) and `longitude` (`-180.0` to `180.0`)              |                             | To match real values                                                                                                                                               |
| Marked `created_at` on `disruption_events` as `NOT NULL` with `DEFAULT CURRENT_TIMESTAMP`                                      |                             | So every event automatically records when it was logged                                                                                                            |
| Column name `affected_trip_id`                                                                                                 |                             | To match your existing `affected_stop_id` naming convention                                                                                                        |

## Technology

- Python with **Flask** for the web app, **SQLite** for the database. Use SQLite syntax, never MySQL or PostgreSQL syntax (for example `AUTOINCREMENT`, never `AUTO_INCREMENT`).
- Use only Python's built-in `sqlite3` module. Do not add an ORM (such as SQLAlchemy) unless I ask for one.
- Keep things simple enough that a beginner can read them.

## Database rules

1. **The schema lives in numbered migration files:** `schema/001_initial.sql`, `schema/002_description.sql` and so on. They are applied in order with `python tools/migrate.py app.db`.
2. **Never edit a migration that has already been applied.** To change the database, add a new numbered file. Never "fix" things by deleting the database.
3. **Every database connection must run `PRAGMA foreign_keys = ON`.** Put this in one function, `get_connection()` in `db.py`, and make every part of the app use that function. SQLite ignores foreign keys without it.
4. **Only parameterised queries.** Values always go in through `?` placeholders, for example `conn.execute("SELECT * FROM loan WHERE id = ?", (loan_id,))`. Never build SQL with f-strings, `.format()`, `%` or `+`.
5. **Constraints belong in the database:** `NOT NULL` for required fields, `UNIQUE` for things that must never repeat, `CHECK` for allowed values and limits, `FOREIGN KEY` for every relationship.
6. **Never choose an `ON DELETE` behaviour by yourself.** Whether deleting a parent row blocks (`RESTRICT`), deletes its children (`CASCADE`) or empties the link (`SET NULL`) is a business decision. Ask me, then record my answer and the reason in `docs/data-model.md`.
7. **The database is the app's memory.** Do not store app data in Python lists, dictionaries or global variables. Data must still be there after the app is stopped and started again.
8. Database files (`*.db`) are never committed to Git. Make sure `.gitignore` contains `*.db`.

## Web app rules

- If something is asked for that does not exist (for example `/loans/999`), return a **404 Not Found** page, never a crash (500).
- If the database rejects data (a constraint fails), show the user a friendly message and keep them on the form. Do not show a Python error page.
- **No secrets in code.** Passwords, API keys and secret keys come from environment variables (for example `os.environ["SECRET_KEY"]`), never typed into a `.py` file.

## Tests

- Write tests with Python's built-in `unittest` (they must also run under `pytest`).
- For every constraint, write a test that tries to put **bad data** in and checks it is **rejected**: a duplicate, a value the CHECK rule forbids, a missing required field, a row pointing at something that does not exist, and the delete rule in action.
- Write one test that proves data survives closing and reopening the database file.
- Tests must use a temporary database, never the real `app.db`.

## How to work with me

- Change only what I asked for. Do not rewrite files I did not mention.
- Explain what you did in plain English. I am not a professional developer.
- **At the end of every reply, list any decision you made that I did not specify** (names, types, limits, delete behaviour, libraries, anything). Use the heading "Decisions I made that you did not specify". If there were none, say so.
