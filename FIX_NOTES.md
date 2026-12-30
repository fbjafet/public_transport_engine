# Fix notes — public_transport_engine

These notes follow the fix sequence from the review: lock it down, add the service layer, fix the data-integrity items, fix the live feed, add migrations and indexes, then add tests.

## What I fixed, and why

**1. Locked the application down (review items 1–5, 11).**
Every page and the live feed now require sign-in, state-changing requests need a CSRF token and the `dispatcher` role (`viewer` accounts are read-only), and sessions end when a password changes or an account is deactivated. The live feed rendered server text with `innerHTML`, which allowed script injection from driver notes or model output; it now uses `textContent`, and a Content-Security-Policy blocks inline scripts as a second layer (see the temporary Tailwind Play CDN exception noted below). The app also refuses to start in production with a missing, short or placeholder `SECRET_KEY`, the debugger is off unless explicitly enabled in development, and the hard-coded database credentials are gone. I did this first because nothing else matters while anyone on the network can publish passenger alerts.

**2. Moved the business logic into a service layer (item 18).**
`services/disruption_service.py` now owns create, regenerate, publish and resolve, and the route handlers only parse input, call it, broadcast and redirect. The draft-creation code that was duplicated in two handlers exists once, and the rules live in a pure, database-free `services/state.py` so they can be tested on their own. I did this before the logic fixes so each rule is fixed in one place instead of twice.

**3. Fixed the data-integrity problems (items 6–10, 12–15).**
Alerts now follow `draft → published → archived`. Publishing is idempotent, archived drafts and alerts on resolved disruptions are refused with a 409, and publishing a new version supersedes the live one, backed by a unique database index so two live versions cannot exist. Route status is no longer overwritten: it is recomputed as the worst status among the route's open disruptions, so a minor incident cannot downgrade a suspension and resolving one of two incidents leaves the right status. Model output is validated and clamped (bad `route_status`, wrong types, over-length SMS and signage text, non-object JSON), and failures are logged and labelled "template" instead of "AI" in the UI. Model calls run with no transaction open, writes for a route are serialised by row locks taken in a fixed order, pages shown after a write read from the primary database, duplicate form submissions are collapsed, and stops are checked against the chosen route.

**4. Fixed the live feed (item 11).**
A client that falls behind is now disconnected cleanly instead of being dropped from the list while its connection stayed open and silent, so the browser reconnects. Events carry ids and a short history is kept, so a reconnecting browser receives what it missed, or reloads if the gap is too large. Connections are capped in total and per user, and the "new disruption" event no longer carries unreviewed model text. I also added `gunicorn.conf.py`, which pins one worker process because the broker lives in process memory.

**5. Added Alembic migrations and indexes (items 20, 22).**
`create_all` at startup is replaced by a baseline migration of the original schema plus a second migration. The second adds the users table, the new disruption columns, the missing indexes, `ON DELETE` rules on the foreign keys, and the one-live-alert-per-channel index. It also recomputes existing route statuses and archives duplicate published alerts so the new constraints can apply to existing data. I did this before any real data exists because retrofitting schema control later is much harder.

**6. Added tests and CI (step 6).**
The suite covers the state rules, model-output validation, the live-feed broker, config checks, the auth gate, CSRF and roles, plus full request flows including escaping, idempotency, state conflicts, derived route status and row-lock concurrency. A GitHub Actions workflow runs it on SQLite and on PostgreSQL, and checks that the migrations apply, round-trip and match the models. This makes "tested before production" something the branch enforces rather than a promise.

### Review follow-up

- **Single app architecture & schema alignment:** Removed the legacy top-level `app.py` and `db.py` so the app runs solely through `app/` with SQLAlchemy and Alembic. Added a SQLite `PRAGMA foreign_keys = ON` event listener in `app/db.py`, aligned `models/transit.py` and the migrations with `data-model.md` (`luas` mode, `affected_trip_id`, `service_alerts.mode`, and `ON DELETE` rules), and ported `tests/test_constraints.py` to SQLAlchemy.
- **Debug mode disabled (`S201`):** Confirmed `debug=True` is absent from application code (`run.py` enables debug mode only when both `APP_ENV=development` and `FLASK_DEBUG=1` are set) and blocked `DEBUG=True` in production inside `validate_config()` in `app/config.py`.
- **Repository hygiene:** Moved the unfinished `week07/` lab folder onto `feature/class_docs` so the review branch contains only application files, and excluded `tools/` and `migrations/` from linting in `ruff.toml`. *(Note: now that `tools/import_gtfs.py` is part of the workflow, either lint it explicitly or decide whether to remove `tools/` from the `ruff.toml` exclusion so CI covers it.)*
- **Explicit state invariant (`S101`):** Replaced the `assert` in `services/state.py` with an explicit `if ...: raise RuntimeError(...)` check so the transition-table sanity check is never stripped under `python -O`.
- **Test-suite lint configuration:** Widened `ruff.toml` per-file ignores to `"tests/**" = ["S101", "S105", "S106", "S107"]` so test assertions and dummy test credentials pass cleanly without suppressing security checks in app code.
- **Formatting & line length:** Configured `line-length = 100` in `ruff.toml`, formatted the codebase with `ruff format .`, and wrapped the remaining long strings so `ruff check .` and `ruff format --check .` pass with zero errors.
- **Tailwind CSS UI rewrite:** Migrated the Jinja templates to Tailwind CSS, added `templates/_macros.html` (`status_pill`), rewrote `static/js/dashboard.js` to apply Tailwind utility classes, and unlinked `static/style.css` from `templates/base.html` (file currently remains on disk).
- **Temporary CSP relaxation (development only):** Added `https://cdn.tailwindcss.com` to `script-src` and `'unsafe-inline'` to `style-src` in `app/security.py` so the Tailwind Play CDN can run locally. Updated `test_security_headers` in `tests/test_access_control.py` to keep forbidding `'unsafe-inline'` in `script-src` while pinning `style-src` to `"style-src 'self' 'unsafe-inline'"`.
- **Offline NTA GTFS importer & static timetable mode:** Added `tools/import_gtfs.py` (Option A: streams directly from gitignored `data/gtfs/*.zip` archives into existing tables with no schema changes; 100% Luas/Irish Rail, top 20% Dublin Bus/Bus Éireann by scheduled trip count) and a `STATIC_TIMETABLE=1` flag in `routes/dashboard.py` that bypasses the `now - 15 min` lookback window so static timetables stay visible without daily re-runs.
- **Docker Compose setup:** Added `docker-compose.yml` running `db` (`postgres:16`, named volume `postgres_data`) and `web` (`build: .`, reading `.env.docker`) so the database and Flask app run as separate managed containers.
- **Docker & Compose hardening:** Added `.dockerignore` (excluding `.git`, `.env*`, `.venv/`, `data/`, `tests/`, `docs/`, and caches). Updated `Dockerfile` to pin `python:3.12-slim-bookworm`, run as non-root `appuser` (no `/app/data` folder since PostgreSQL uses the `postgres_data` volume), add a `HEALTHCHECK` against `/healthz`, and run `gunicorn -c gunicorn.conf.py --bind 0.0.0.0:5000 run:app` (keeping 1 worker). Added pinned `gunicorn; sys_platform != "win32"` to `requirements.txt`. Updated `docker-compose.yml` to read Postgres credentials from `.env` and bind port `5432` to `127.0.0.1`.

## What I am knowingly leaving, and why

**Temporary Tailwind Play CDN and relaxed CSP.** Loading the unpinned `https://cdn.tailwindcss.com` script without Subresource Integrity and enabling `'unsafe-inline'` in `style-src` weakens the CSP and is unsuitable for production. Before deploying, compile Tailwind locally into `static/style.css` and revert both `app/security.py` and `tests/test_access_control.py` back to strict `'self'`.

**GTFS Option A importer trade-offs.** To avoid schema changes, `tools/import_gtfs.py` fits static GTFS feeds into the existing operational tables with the following known limitations:
- Ranks Dublin Bus and Bus Éireann by total scheduled trip count as a proxy for ridership (static GTFS has no passenger counts).
- Stores only one canonical trip's stops per route in `route_stops` (dropping opposite-direction-only stops, branch variants, and duplicate loop visits).
- Stores only each trip's earliest departure time (not intermediate stop passing times), and does not store `feed_info.txt` version/expiry metadata.
- Re-running the importer deletes and re-inserts `Trip` rows for imported routes, which triggers `ON DELETE SET NULL` on `DisruptionEvent.affected_trip_id`.
- Post-midnight GTFS times (`>= 24:00:00`) converted with `timedelta` in `Europe/Dublin` can shift by 1 hour across DST transition nights.
- `STATIC_TIMETABLE=1` keeps the route detail view pinned to the first 25 earliest departures of the static snapshot until switched back to daily 24–48h rolling updates.
- Migration `0002` uses `op.create_check_constraint` directly and remains PostgreSQL-only (SQLite cannot run `alembic upgrade head` without batch mode).

**"Published" still only means a database flag and a live-feed event.** Nothing is sent to an SMS gateway, signage controller or public website, because no delivery integration exists in the code and I would be guessing at your providers. Real delivery should be added as a separate step after the commit, with its own retries and failure state.

**The live feed and the rate limiters are in-process.** They are correct for one worker process (what `gunicorn.conf.py` configures) and wrong for several, because each process would see only some clients and only its own counters. Scaling out needs Redis or PostgreSQL `LISTEN/NOTIFY`. I did not add that infrastructure for a single-instance app.

**Rate limiting depends on seeing real client addresses.** Behind a reverse proxy, set `TRUSTED_PROXY_COUNT` or every user shares the proxy's address and the login limits trigger for everyone. I left that as a documented deployment setting rather than guessing your network layout.

**Account management is minimal.** Users are created and passwords changed with the `flask` CLI. There is no admin screen, self-service reset, multi-factor sign-in, or audit trail of who published what; the alerts table does not record the publishing user. Those are product decisions that need your input, and the CLI is enough for a small dispatcher team to start.

**Prompt injection is contained, not eliminated.** The note is delimited as data, output is validated, and the model cannot rate an incident below what a keyword check found. Over-warning on a false keyword match is the deliberate trade-off. A person still reviews every draft before it is published, and that review is the real control.

**Resolving a disruption archives drafts but leaves published alerts as history.** They disappear from the dashboard feed, but with no delivery integration there is nothing to withdraw. Once delivery exists, resolving should send a "service restored" message.

**I did not restructure the package layout.** `models`, `routes`, `services` and `seeds` still sit beside `app`, and the database engines are still created at import time. Moving them would touch every import in the project for no security or correctness gain; I only made the read engine reuse the write engine when there is no replica. Fix it as its own change once the tests are running in CI.

**Read-after-write protection is time-based.** After a write, that user's reads go to the primary for 30 seconds. It does not guarantee a different user sees the change on a lagging replica.

**Smaller items.**
- Top-level runtime and dev dependencies are pinned with `==` (with `gunicorn` added for production), without a full transitive lockfile or automated CI vulnerability scan (`bandit` and `pip-audit` are included in `requirements-dev.txt` for manual checks).
- Seed trip times are relative to "now" and go stale.
- Status badge mappings now live in `templates/_macros.html` and `static/js/dashboard.js` rather than CSS; live SSE badges in `dashboard.js` currently omit the Unicode glyphs used by `_macros.html` and default unknown statuses to green instead of neutral grey.
- `static/style.css` is unlinked from `templates/base.html` and left on disk as dead code until deleted or replaced by a local Tailwind build.
- Lists are not paginated; loading the GTFS snapshot significantly increases route and stop counts (especially the `<select>` stop dropdown in `disruption_new.html`).
- TLS termination is expected from your proxy; HSTS is set directly by the app in `app/security.py`.

**Intentional deviations from the lecturer's example `Dockerfile`.**

| Topic | Lecturer's Example | What Was Implemented | Why |
| :--- | :--- | :--- | :--- |
| **Gunicorn workers** | `--workers 2` | Kept **1 worker** (`gthread`) via `gunicorn -c gunicorn.conf.py --bind 0.0.0.0:5000 run:app` | The live SSE broker and rate limiters run in process memory. Multiple worker processes would isolate subscribers and counters, causing missed live events and inconsistent rate limits. |
| **Health check endpoint** | `http://localhost:5000/` | `http://127.0.0.1:5000/healthz` | Authentication is default-deny, so `/` requires login and redirects unauthenticated requests. `/healthz` is the dedicated public endpoint returning `{"status": "ok"}` (using `127.0.0.1` also avoids IPv6 resolution issues inside slim containers). |
| **Persistent data storage** | Writable `/app/data` folder with a mounted volume (for SQLite) | Named PostgreSQL volume (`postgres_data`) in `docker-compose.yml`; no `/app/data` folder created | The containerized app uses PostgreSQL rather than SQLite. All persistent data lives in the `db` container's volume, so the `web` container needs no local writable data directory for `appuser`. |

**Verification status.** Local SQLite `pytest` passed (**183 passed, 2 skipped, 7 xfailed**), `ruff check` passed on `tools/import_gtfs.py` and `routes/dashboard.py`, and Alembic migration `0002 (head)` was verified against PostgreSQL in Docker. PostgreSQL row-lock concurrency tests and Alembic migration round-trip checks are verified by `.github/workflows/ci.yml`. Docker Compose `web` image rebuilt and verified `(healthy)`, running as `appuser` with 1 Gunicorn worker and no secrets/`data/` copied into the container.
