# Project rules for AI coding agents

This file tells any AI coding agent (Cursor, GitHub Copilot, Gemini CLI, Claude Code and others) how to work on this project. Read it before making changes, and follow it every time.

## About this project

- **What the app does, in one or two sentences:** A secured, role-based dispatcher dashboard for monitoring bus, rail, and Luas operations, logging route disruptions, generating AI-assisted (with template fallback) multi-channel passenger alerts (web, SMS, digital signage), and broadcasting live SSE updates. 
- **The main things (entities) the app stores:** `users`, `routes`, `stops`, `route_stops`, `trips`, `disruption_events`, `service_alerts`
- **How they connect:** Many **routes** (`routes`) link to many **stops** (`stops`) in sequence via `route_stops`. One **route** has many **trips** (`trips.route_id` -> `routes.id`) and many **disruption events** (`disruption_events.route_id` -> `routes.id`). Each **disruption event** optionally references one affected **stop** (`affected_stop_id` -> `stops.id`) and one affected **trip** (`affected_trip_id` -> `trips.id`). One **disruption event** has many **service alerts** (`service_alerts.disruption_id` -> `disruption_events.id`).
- **The full data model lives in:** `docs/data-model.md`, and the current application specification lives in `specification.md`. Treat them as the source of truth. If the code and those files disagree, stop and ask me.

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

- Python 3.11+ with **Flask 3.x** (`app/`, `routes/`, `services/`, `templates/`, `static/`).  **SQLite** for the database. Use SQLite syntax, never MySQL or PostgreSQL syntax (for example `AUTOINCREMENT`, never `AUTO_INCREMENT`).
- **SQLAlchemy 2.0** ORM (`models/`) with **PostgreSQL** (`psycopg`) in production (optional read replica) and **SQLite** for local/CI tests. 
- **Alembic** (`migrations/versions/`) for schema migrations. - Keep code modular, readable, and consistent with `ruff.toml` (line length 100).
- Keep things simple enough that a beginner can read them.

## Database rules

1. **The schema lives in numbered migration files:** `schema/001_initial.sql`, `schema/002_description.sql` and so on. They are applied in order with `python tools/migrate.py app.db`.
2. **Never edit a migration that has already been applied.** To change the database, add a new numbered file. Never "fix" things by deleting the database.
3. **Every database connection must run `PRAGMA foreign_keys = ON`.** Put this in one function, `get_connection()` in `db.py`, and make every part of the app use that function. SQLite ignores foreign keys without it.
4. **No raw string-concatenated SQL.** Use SQLAlchemy ORM/Core expressions or bound parameters (`text()` with `:param`). Never build SQL with f-strings, `.format()`, `%`, or `+`.
5. **Constraints belong in the database and `models/constants.py`:** `NOT NULL`, `UNIQUE`, `CHECK`, `FOREIGN KEY`, and partial unique indexes are defined in `models/` and mirrored in `migrations/`. 
6. **Never choose an `ON DELETE` behaviour by yourself.** Ask me, then record my answer and reason in `docs/data-model.md`. 
7. **All write workflows go through `services/disruption_service.py`**, with LLM calls run outside open DB transactions and row locks acquired in `route -> disruption -> alert` order.
8. Database files (`*.db`) are never committed to Git. Make sure `.gitignore` contains `*.db`.

## Web app rules

- If something is asked for that does not exist (for example `/loans/999`), return a **404 Not Found** page, never a crash (500).
- If the database rejects data (a constraint fails), show the user a friendly message and keep them on the form. Do not show a Python error page.
- **Default-deny security (`app/security.py`):** Every route except `/login`, `/healthz`, and `/static/*` requires sign-in. Write actions require CSRF tokens and the `dispatcher` role (`viewer` is read-only). 
- **Friendly error pages (`app/errors.py`):** Return clean 400/403/404/409 pages via `templates/error.html`; never expose stack traces.
- **No secrets in code:** `SECRET_KEY`, `DATABASE_URL`, and `LLM_API_KEY` come from environment variables (`.env` locally, never committed).

## Tests

- Write tests with Python's built-in `unittest` (they must also run under `pytest`). Run tests with `python -m pytest -q` and linting with `python -m ruff check . && python -m ruff format --check .`
- Write one test that proves data survives closing and reopening the database file.
- Every database constraint (`UNIQUE`, `CHECK`, `NOT NULL`, `FOREIGN KEY`, `ON DELETE RESTRICT` / `SET NULL`) and persistence rule must be tested in `tests/test_constraints.py`.
- Tests must use an isolated temporary SQLite database or `TEST_DATABASE_URL` (database name containing `test`), never `DATABASE_URL` from `.env`, and never the real `app.db`

## How to work with me

- Change only what I asked for. Do not rewrite files I did not mention.
- Explain what you did in plain English. I am not a professional developer.
- **At the end of every reply, list any decision you made that I did not specify** (names, types, limits, delete behaviour, libraries, anything). Use the heading "Decisions I made that you did not specify". If there were none, say so.
