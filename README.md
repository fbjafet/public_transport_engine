# Transit Disruption & Notification Engine

Flask app for logging transit disruptions, drafting passenger alerts with an LLM (with a template fallback), and publishing them to a live dispatcher feed. See `FIX_NOTES.md` for what changed and what is deliberately left.

## Local development

```bash
python -m venv .venv
source .venv/bin/activate                            # macOS/Linux
source .venv/Scripts/activate                        # Windows (Git Bash)
# .venv\Scripts\activate                             # Windows (PowerShell/CMD)

pip install -r requirements-dev.txt
cp .env.example .env                                 # then fill in SECRET_KEY and DATABASE_URL
python -c "import secrets; print(secrets.token_urlsafe(48))"   # use as SECRET_KEY

set -a && source .env && set +a                      # load .env into current shell
alembic upgrade head                                 # requires PostgreSQL (see note below)
python -m seeds.seed_data                            # optional demo data
flask --app run create-user alice --role dispatcher  # prompts for a 12+ character password
python run.py                                        # http://127.0.0.1:5000
```

> **Note:** `alembic upgrade head` requires **PostgreSQL** because migration `0002` uses `op.create_check_constraint`, which SQLite does not support without batch mode. For throwaway local SQLite testing, set `AUTO_CREATE_SCHEMA=1` instead.

Roles: `dispatcher` can log, regenerate, publish and resolve; `viewer` is read-only.

## Docker Compose

Make sure `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` are set in `.env` (see `.env.example`). Compose binds PostgreSQL to `127.0.0.1:5432` (localhost only) and runs Flask via Gunicorn as a non-root user (`appuser`) with a `/healthz` health check.

To run PostgreSQL and Flask together in separate containers using `.env.docker`:

```bash
docker compose up -d --build                         # build and start db + web
docker compose exec web alembic upgrade head         # run migrations
docker compose exec web flask --app run create-user alice --role dispatcher
docker compose exec web flask --app run create-user bob --role viewer
```

*(In Windows Git Bash, prefix `docker compose exec` with `winpty` if you get a TTY error.)*

To consult static GTFS schedules inside Docker, add `STATIC_TIMETABLE=1` to `.env.docker` and run `docker compose up -d`. Open `http://127.0.0.1:5000`.

Stop the stack when finished:

```bash
docker compose down                                  # keeps the postgres_data volume intact
```

> **Warning:** Do **not** add `-v` (`docker compose down -v`) unless you intentionally want to wipe the `postgres_data` volume, including user accounts and imported GTFS data.

## GTFS static import (NTA)

The app includes an offline CLI importer (`tools/import_gtfs.py`) that streams schedules directly from zipped NTA GTFS feeds into the existing tables with no schema changes:

- **Luas & Irish Rail:** 100% of routes
- **Dublin Bus & Bus Éireann:** top 20% of routes by scheduled trip count

Place the four downloaded archives in `data/gtfs/` (**do not unzip them**; `data/` is gitignored):

- `GTFS_LUAS.zip`
- `GTFS_Irish_Rail.zip`
- `GTFS_Dublin_Bus.zip`
- `GTFS_Bus_Eireann.zip`

With `.venv` active and `DATABASE_URL` pointing to your database (use `localhost:5432` when importing from the host into Docker Compose):

```bash
python tools/import_gtfs.py --dry-run                # parse and print counts without writing
python tools/import_gtfs.py                          # run the import
```

Set `STATIC_TIMETABLE=1` when running the server so the route detail page displays the stored static trips without hiding departures older than 15 minutes. If `STATIC_TIMETABLE=1` is loaded in your shell, override it when running tests (`STATIC_TIMETABLE=0 python -m pytest -q`).

## Upgrading an existing database

The old app created tables with `create_all`. Take a backup, then:

```bash
alembic stamp 0001      # tell Alembic the existing schema is the baseline
alembic upgrade head    # users table, new columns, indexes, ON DELETE rules
```

`0002` recomputes every route's status from its open disruptions and archives any duplicate published alerts on the same channel. Review the result on a copy first.

## Tests & linting

```bash
python -m pytest -q                                   # SQLite, no setup
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/transit_test python -m pytest -q
python -m ruff check . && python -m ruff format --check .
```

The test database name must contain `test`; the suite wipes its tables. Row-lock concurrency tests run only on PostgreSQL. Tests never use `DATABASE_URL` from `.env`.

CI (`.github/workflows/ci.yml`) runs the suite on SQLite and PostgreSQL, then checks that migrations apply, match the models (`alembic check`) and round-trip.

---

## Before production

- [ ] CI is green on the branch, including the PostgreSQL job
- [ ] Migration rehearsed on a copy of production data
- [ ] `APP_ENV=production` (or unset), a random `SECRET_KEY` of 32+ characters, a dedicated database user
- [ ] Replace the Tailwind Play CDN with a locally compiled `static/style.css` and revert `app/security.py` and `tests/test_access_control.py` back to strict `'self'` CSP
- [ ] Do not expose PostgreSQL port `5432` to `0.0.0.0` (bind to `127.0.0.1:5432:5432` or keep it on the internal Docker network only; `docker-compose.yml` already binds to `127.0.0.1` locally)
- [ ] Unset `STATIC_TIMETABLE` and switch `tools/import_gtfs.py` to daily 24–48h rolling updates if live departures are required
- [ ] Served over HTTPS; behind a proxy set `TRUSTED_PROXY_COUNT` (otherwise login rate limits count the proxy's address)
- [ ] Run with `gunicorn -c gunicorn.conf.py run:app`, **one worker process** (the live feed is in-process)
- [ ] Dispatcher and viewer accounts created; no default accounts exist
- [ ] LLM key set (or intentionally empty to use templates) and `LLM_API_URL` is https
- [ ] Manual pass: sign in, log a disruption, regenerate, publish, resolve; confirm a viewer cannot write; confirm the feed updates in two browsers

## Layout

```text
app/                config, db, security (auth/CSRF/limits/headers), consistency, errors, cli
models/             constants (single source of enums), transit, user
services/           state (pure rules), ai_service, disruption_service, sse_service
routes/             auth, dashboard, disruptions (thin HTTP layer)
migrations/         0001 baseline, 0002 security/state/indexes
tools/              import_gtfs.py (offline NTA GTFS CLI importer)
data/gtfs/          local gitignored NTA GTFS .zip archives
templates/ static/ seeds/ tests/
docker-compose.yml  local PostgreSQL + Flask Compose stack
Dockerfile
.dockerignore
gunicorn.conf.py
```

## Security highlights

| Control | Implementation | Tests |
| :--- | :--- | :--- |
| Auth, RBAC (`dispatcher`/`viewer`) & session invalidation | `app/security.py`, `routes/auth.py` | `tests/test_auth.py`, `tests/test_access_control.py` |
| CSRF tokens (`hmac.compare_digest`) & rate limiting | `app/security.py` | `tests/test_security_units.py`, `tests/test_access_control.py` |
| XSS protection (`textContent` + CSP\*), HSTS & open-redirect checks | `app/security.py`, `static/`, `templates/` | `tests/test_security_units.py`, `tests/test_sse.py` |
| Prompt-injection-resistant severity floor | `services/ai_service.py`, `services/state.py` | `tests/test_ai_service.py`, `tests/test_state.py` |
| Fail-closed production config (`DEBUG` blocked, strong `SECRET_KEY`) | `app/config.py`, `run.py` | `tests/test_security_units.py` |

*\*Note: During local development, the CSP in `app/security.py` temporarily allows `https://cdn.tailwindcss.com` in `script-src` and `'unsafe-inline'` in `style-src` for the Tailwind Play CDN. See the **Before production** checklist and `FIX_NOTES.md`.*