# Multimodal Public Transit Disruption & Passenger Notification Engine — Specification

## Purpose
A secured, role-based dispatcher dashboard for monitoring Irish multimodal public transit operations (bus, rail, and Luas), logging route disruptions, generating AI-assisted (with deterministic template fallback) multi-channel passenger alerts (web, SMS, digital signage), and broadcasting real-time operational updates to signed-in staff.

## Users & Roles
Authentication is **default-deny**: every page and the live event stream require a signed-in account, except `/login`, `/healthz`, and `/static/*`.

- **`dispatcher`**: Full operational access — view dashboards/routes, log disruptions, regenerate alert drafts, publish alerts, and resolve disruptions.
- **`viewer`**: Read-only access — view dashboards, routes, timetables, disruption details, live published alerts, and the SSE feed. All write routes and `/disruptions/new` return `403 Forbidden`.
- **Account Management**: Provisioned via Flask CLI (`flask --app run create-user <username> --role <dispatcher|viewer>` and `flask --app run set-password <username>`). Usernames match `^[a-z0-9._-]{3,80}$`; passwords require at least 12 characters. No default accounts exist.

## Entities & Data Model
All enum literals live in `models/constants.py` as the single source of truth shared by SQLAlchemy models, `CHECK` constraints, the state machine, AI validation, and Alembic migrations. Timestamps are stored in UTC (`DateTime(timezone=True)`) and rendered in `APP_TIMEZONE` (default `Europe/Dublin`).

### User (`users`)
- `id` (integer, primary key)
- `username` (string, required, unique, max 80)
- `password_hash` (string, required, max 255, Werkzeug hash)
- `role` (one of: `dispatcher`, `viewer` — required, default `viewer`)
- `is_active` (boolean, required, default `true`)
- `created_at` (timestamp UTC, required)

### Route (`routes`)
- `id` (integer, primary key)
- `route_code` (string, required, unique, max 20)
- `name` (string, required, max 150)
- `mode` (one of: `bus`, `rail`, `luas` — required)
- `status` (one of: `normal`, `delayed`, `diverted`, `suspended` — required, default `normal`; **derived** as the worst `route_status` among the route's open disruptions, never set directly)

### Stop (`stops`)
- `id` (integer, primary key)
- `stop_code` (string, required, unique, max 20)
- `name` (string, required, max 150)
- `latitude` (float, required, `-90.0` to `90.0`)
- `longitude` (float, required, `-180.0` to `180.0`)
- `has_digital_signage` (boolean, required, default `false`)

### RouteStop (`route_stops` — join table)
- `route_id` (integer, composite PK, FK -> `routes.id` `ON DELETE RESTRICT`)
- `stop_id` (integer, composite PK, FK -> `stops.id` `ON DELETE RESTRICT`)
- `stop_sequence` (integer, required, `>= 1`, unique per `route_id`)
- Index: `ix_route_stops_stop_id` on `(stop_id)`

### Trip (`trips`)
- `id` (integer, primary key)
- `route_id` (integer, required, FK -> `routes.id` `ON DELETE RESTRICT`)
- `headsign` (string, required, max 150)
- `scheduled_departure` (timestamp UTC, required)
- `delay_minutes` (integer, required, default `0`, `>= 0`)
- `status` (one of: `scheduled`, `active`, `delayed`, `cancelled` — required, default `scheduled`)
- Index: `ix_trips_route_departure` on `(route_id, scheduled_departure)`

### DisruptionEvent (`disruption_events`)
- `id` (integer, primary key)
- `route_id` (integer, required, FK -> `routes.id` `ON DELETE RESTRICT`)
- `affected_stop_id` (integer, optional, FK -> `stops.id` `ON DELETE RESTRICT`)
- `affected_trip_id` (integer, optional, FK -> `trips.id` `ON DELETE SET NULL`)
- `raw_driver_note` (text, required; cleaned of control chars, max 2,000 chars)
- `severity` (one of: `minor`, `major`, `critical` — required, default `minor`)
- `route_status` (one of: `delayed`, `diverted`, `suspended` — required, default `delayed`)
- `diversion_summary` (text, optional; capped at 600 chars)
- `summary_source` (one of: `ai`, `template` — required, default `template`)
- `status` (one of: `open`, `resolved` — required, default `open`)
- `created_at` (timestamp UTC, required)
- `resolved_at` (timestamp UTC, optional)
- Indexes: `ix_disruption_events_route_status` on `(route_id, status)`, `ix_disruption_events_status_created` on `(status, created_at)`

### ServiceAlert (`service_alerts`)
- `id` (integer, primary key)
- `disruption_id` (integer, required, FK -> `disruption_events.id` `ON DELETE RESTRICT`)
- `mode` (one of: `bus`, `rail`, `luas` — required)
- `channel` (one of: `web`, `sms`, `signage` — required)
- `tone` (one of: `urgent`, `informational` — required)
- `message_body` (string, required, max 500)
- `status` (one of: `draft`, `published`, `archived` — required, default `draft`)
- `published_at` (timestamp UTC, optional)
- Indexes:
  - `ix_service_alerts_disruption_status` on `(disruption_id, status)`
  - `ix_service_alerts_status_published` on `(status, published_at)`
  - Partial unique index `uq_service_alerts_one_published` on `(disruption_id, channel) WHERE status = 'published'` (at most one live alert per disruption and channel)

## Routes & Access Rules

| Method | Path | Access | Does |
|---|---|---|---|
| GET | `/healthz` | Public | Health check returning `{"status": "ok"}` |
| GET, POST | `/login` | Public (CSRF on POST) | Render sign-in form; authenticate user with timing-attack protection and rate limiting; redirect to validated same-site `next` or `/` |
| POST | `/logout` | Any signed-in user (CSRF) | Clear session and redirect to `/login` |
| GET | `/` | Any signed-in user | Dispatcher dashboard: active disruptions, live SSE feed (seeded with up to 8 live published alerts), and network route statuses |
| GET | `/routes` | Any signed-in user | List all routes with stop counts and operational status |
| GET | `/routes/<id>` | Any signed-in user | Show route details, ordered stops (with signage badges), upcoming trips (`now - 15 min`, limit 25; when `STATIC_TIMETABLE=1`, bypasses the lookback filter to show the first 25 stored trips ordered by `scheduled_departure`), and active disruptions (`404` if missing) |
| GET | `/disruptions/new` | `dispatcher` only | Form to log a driver note/incident; client-side stop selector filters stops belonging to the chosen route |
| POST | `/disruptions` | `dispatcher` (CSRF, LLM rate limit) | Validate route/stop ownership, run AI/template analysis & alert drafting outside DB transactions, deduplicate within 2 minutes, persist disruption + drafts, recompute route status, broadcast `disruption_created`, redirect to `/disruptions/<id>` |
| GET | `/disruptions/<id>` | Any signed-in user | Show disruption details, provenance-labelled diversion summary (`ai` vs `template`), and non-archived alerts (`404` if missing) |
| POST | `/disruptions/<id>/alerts` | `dispatcher` (CSRF, LLM rate limit) | Regenerate drafts for open disruption in chosen tone (`informational` or `urgent`), archiving un-published drafts while keeping published alerts live; returns `409` if resolved |
| POST | `/alerts/<id>/publish` | `dispatcher` (CSRF) | Idempotently publish a draft alert on an open disruption, archiving any prior live alert on the same channel, broadcast `alert_published`, redirect back; returns `409` if archived or disruption is resolved |
| POST | `/disruptions/<id>/resolve` | `dispatcher` (CSRF) | Idempotently resolve disruption, stamp `resolved_at`, archive remaining drafts, recompute route status, broadcast `disruption_resolved`, redirect to `/` |
| GET | `/events/stream` | Any signed-in user (`401` JSON if signed out) | Server-Sent Events (SSE) stream supporting `Last-Event-ID` replay, keep-alives, and `resync`; returns `503` if broker is at capacity |

## Domain Rules & Workflows
- **Derived Route Status (`services/state.py`):** `Route.status` is always the highest-ranked `route_status` (`normal < delayed < diverted < suspended`) among its open disruptions, returning to `normal` when none remain open.
- **Severity–Status Coherence:** Allowed pairs are `minor -> (delayed)`, `major -> (delayed, diverted)`, `critical -> (diverted, suspended)`. Out-of-range AI values are clamped to the nearest allowed status. Default tone is `urgent` for `critical` and `informational` otherwise.
- **Alert Lifecycle:** `draft -> published -> archived` (and `draft -> archived`). Publishing a new draft supersedes (archives) any currently published alert for the same `(disruption_id, channel)`.
- **Signage Gating:** A `signage` alert draft is generated only when the selected `affected_stop` has `has_digital_signage = true`, or (when no stop is specified) at least one stop mapped to the route has digital signage.
- **Stop Validation:** An `affected_stop_id` must exist and be mapped to the selected `route_id` in `route_stops`, otherwise the request is rejected (`400`).
- **Concurrency & Locking:** All write workflows in `services/disruption_service.py` run LLM calls with no open DB transaction, then acquire row-level locks (`SELECT ... FOR UPDATE`) in strict `route -> disruption -> alert` order to prevent race conditions and deadlocks on PostgreSQL.
- **Duplicate Submission Guard:** Identical open disruptions (same route, stop, and cleaned note) within a 2-minute window return the existing disruption without creating a duplicate; forms also disable submit buttons client-side (`data-once`).
- **Read-Your-Writes (`app/consistency.py`):** After any write, the user's session is stamped so their subsequent reads hit the primary database for `READ_AFTER_WRITE_SECONDS` (default 30s) before returning to `READ_REPLICA_URL`.

## AI / LLM Advisory Pipeline (`services/ai_service.py`)
- Calls an OpenAI-compatible Chat Completions endpoint (`LLM_API_URL`, default `gpt-4o-mini`, `response_format: json_object`, `temperature: 0.3`, configurable `LLM_TIMEOUT_SECONDS`).
- **Prompt-Injection Containment:** Untrusted driver notes are wrapped in `<driver_note>` tags with `<` / `>` sanitized. A deterministic keyword heuristic (with word boundaries and negation handling) sets a **severity floor** so model output or injected text cannot downgrade a `critical` or `major` incident.
- **Validation & Fallback:** All LLM responses are validated for schema, types, and channel character limits (`web <= 450`, `sms <= 160`, `signage <= 120`, `summary <= 600`). Missing, invalid, or timed-out responses fall back cleanly per field/channel to deterministic templates, recorded in `summary_source = 'template'` and labelled in the UI.
- **Human-in-the-Loop:** Drafts are never auto-published, and `disruption_created` SSE events carry metadata only (no unreviewed model text).

## Real-Time Feed (`services/sse_service.py` & `static/js/dashboard.js`)
- In-process `EventBroker` with monotonic event IDs, a 200-event ring buffer for `Last-Event-ID` replay, and 15-second keep-alives.
- Enforces global (`SSE_MAX_CLIENTS`, default 100) and per-user (`SSE_MAX_PER_USER`, default 3, evicting oldest) connection caps. Slow clients (queue size 50) are disconnected cleanly so browsers reconnect and replay; gaps beyond history emit `event: resync` to trigger a page reload.
- Client script (`static/js/dashboard.js`) renders all server-supplied strings exclusively via `textContent` (never `innerHTML`).

## GTFS Static Importer (`tools/import_gtfs.py`)
- **Offline CLI (No Web Upload):** Streams CSVs directly from zipped NTA GTFS archives in `data/gtfs/` (gitignored) into the existing `Route`, `Stop`, `route_stops`, and `Trip` tables without schema changes or `extractall()`. Supports `--data-dir`, `--date` (default: today), and `--dry-run`.
- **Scope & Ranking:** Imports 100% of routes for Luas (`GTFS_LUAS.zip`) and Irish Rail (`GTFS_Irish_Rail.zip`), and the top 20% (rounded up) for Dublin Bus (`GTFS_Dublin_Bus.zip`) and Bus Éireann (`GTFS_Bus_Eireann.zip`) ranked by total scheduled trip count in `trips.txt`.
- **Identifiers & Sanitization:** Prefixes `route_code` with `LUAS-`, `IR-`, `DB-`, or `BE-`; keeps `stop_code` unprefixed (falling back to `stop_id`). Codes exceeding 20 characters are truncated with a 4-character SHA-1 hex suffix. Control characters are stripped and text is truncated to column limits (`20` / `150`).
- **Schedules & Stop Sequences:** Builds `route_stops` from one canonical trip (most stops) per route, renumbered contiguously `1..N`. Stores each trip's earliest departure time as UTC in `Trip.scheduled_departure` (converted from `Europe/Dublin`, supporting `>= 24:00:00` post-midnight rollovers). Skips `shapes.txt`, `translations.txt`, and `feed_info.txt`.
- **Upsert & Refresh Behaviour:** Upserts `Route` (preserving derived `status`) and `Stop` (preserving `has_digital_signage`) in batches of 2,000, committing per operator. Replaces `route_stops` and `Trip` rows for imported routes on re-run (triggering `ON DELETE SET NULL` on `DisruptionEvent.affected_trip_id`).
- **Static Mode vs. Daily Updates:** Designed for static consultation paired with `STATIC_TIMETABLE=1` (no daily re-runs required). Instructions for switching to daily 24–48h rolling updates are documented inline as comments in `tools/import_gtfs.py`.

## Security & Configuration (`app/config.py`, `app/security.py`)
- **Fail-Closed Startup (`validate_config`):** Refuses to start without `SECRET_KEY`. In `production` (default when `APP_ENV` is unset), requires a non-placeholder `SECRET_KEY >= 32` chars, `DATABASE_URL`, `SESSION_COOKIE_SECURE=1`, `DEBUG=False`, and `https://` for `LLM_API_URL` when `LLM_API_KEY` is set.
- **Session & Cookie Hardening:** `HttpOnly`, `SameSite=Lax`, `Secure` in production, 8-hour default lifetime (`SESSION_HOURS`), session cleared on login (anti-fixation), password-hash fingerprint (`session["pw"]`) checked on every request against the primary DB so password resets and account deactivation take effect immediately.
- **CSRF & Rate Limiting:** Synchronizer CSRF token validated with `hmac.compare_digest` on all non-safe methods. In-process `SlidingWindowLimiter` enforces 30 login attempts/15 min per IP, 5 failed logins/15 min per IP+username pair, and 10 LLM actions/min per user (`429 Too Many Requests`).
- **Headers & Proxy Support:** CSP with a **temporary development exception** allowing `https://cdn.tailwindcss.com` in `script-src` and `'unsafe-inline'` in `style-src` for the Tailwind Play CDN (with `frame-ancestors 'none'` and inline scripts still blocked; must be reverted back to strict `'self'` alongside `tests/test_access_control.py` once Tailwind is compiled locally for production). Also sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `Cache-Control: no-store` on dynamic responses, HSTS on HTTPS, and optional `ProxyFix` via `TRUSTED_PROXY_COUNT`.
- **Error Handling (`app/errors.py`):** Maps `ServiceError` (`Invalid` 400, `NotFound` 404, `Conflict` 409) and `HTTPException` to `templates/error.html` without exposing stack traces.

## Technical Architecture & Tooling
- **Stack:** Python 3.11+, Flask 3.x, SQLAlchemy 2.x, `psycopg` (PostgreSQL primary + optional read replica; SQLite supported for local/CI tests with `PRAGMA foreign_keys = ON`), Alembic migrations (`0001_baseline`, `0002_security_state_indexes` — note that migration `0002` requires PostgreSQL due to `op.create_check_constraint` without batch mode), Jinja2 templates extending `templates/base.html` (with `templates/_macros.html`), Tailwind CSS (currently loaded via Play CDN; legacy `static/style.css` is unlinked), minimal vanilla JS (`dashboard.js`, `forms.js`), `tzdata`.
- **Local Containerized Runtime:** `docker-compose.yml` runs `db` (`postgres:16`, backed by named volume `postgres_data`, reading credentials from `.env`, and bound to `127.0.0.1:5432:5432`) and `web` (built from `python:3.12-slim-bookworm` with `.dockerignore`, configured via `.env.docker`, running as non-root `appuser` with a `/healthz` `HEALTHCHECK`) as separate managed containers.
- **Production Runtime:** `gunicorn -c gunicorn.conf.py run:app` pinned to **1 worker process** (`gthread`, `threads = SSE_MAX_CLIENTS + 25`) because the SSE broker and rate limiters are in-process. Inside Docker, `CMD` overrides `gunicorn.conf.py`'s default `127.0.0.1:8000` bind with `--bind 0.0.0.0:5000`.
- **Repository Layout:** `app/`, `models/`, `services/`, `routes/`, `migrations/`, `tools/`, `data/` (gitignored), `templates/`, `static/`, `seeds/`, `tests/`, `docs/`, `.github/workflows/`, `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `gunicorn.conf.py`.
- **Local Containerized Runtime:** `docker-compose.yml` runs `db` (`postgres:16` backed by named volume `postgres_data`) and `web` (`build: .`, configured via `.env.docker`) as separate managed containers.
- **Production Runtime:** `gunicorn -c gunicorn.conf.py run:app` pinned to **1 worker process** (`gthread`, `threads = SSE_MAX_CLIENTS + 25`) because the SSE broker and rate limiters are in-process.
- **Repository Layout:** `app/`, `models/`, `services/`, `routes/`, `migrations/`, `tools/`, `data/` (gitignored), `templates/`, `static/`, `seeds/`, `tests/`, `docs/`, `.github/workflows/`, `docker-compose.yml`.
- **Seed Script (`seeds/seed_data.py`):** Populates Dublin-based demo stops (`S01`–`S06`), routes (`B-39A`, `R-DART`, `T-RED`), `route_stops`, relative-time trips, sample open disruptions, and sample alerts, deriving route statuses via `worst_route_status`.
- **Testing & CI:** `pytest` suite (`tests/`) covering pure state rules, AI validation/heuristics, SSE broker behavior, config/security unit tests, RBAC/CSRF access control, auth flows, DB constraints/delete rules, and end-to-end disruption workflows (including PostgreSQL row-lock concurrency). `.github/workflows/ci.yml` runs SQLite tests (Python 3.11 & 3.13), PostgreSQL 16 tests (Python 3.12), and Alembic `upgrade`/`check`/`downgrade`/`upgrade` verification. Code style and security checks enforced with `ruff` (`ruff.toml`, line length 100).

## Out of Scope / Known Limitations
- Real external delivery to SMS gateways, digital signage controllers, or public web feeds (publishing updates the database and broadcasts to the internal SSE feed only)
- Automated "service restored" outbound messages upon disruption resolution
- Multi-worker / multi-instance horizontal scaling for SSE and rate limiting (requires Redis or PostgreSQL `LISTEN/NOTIFY`)
- Web UI for user administration, self-service password reset, MFA, and per-user publishing audit logs
- Automated daily GTFS-static rolling updates, GTFS-RT real-time delays, intermediate stop passing times, multi-direction `route_stops`, and stored `feed_info.txt` version/expiry metadata
- Live GPS/AVL vehicle telemetry, public passenger-facing portal, multi-language translation, pagination, and historical analytics