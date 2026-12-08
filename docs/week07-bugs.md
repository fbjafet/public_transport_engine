# Week 7 - Bugs found by checking and testing

## Step 1 - Spec-Driven Boundary Test Findings

| Failing Test Case(s) | Observed Behavior | Root Cause in Code | Classification | Recommended Action |
| :--- | :--- | :--- | :--- | :--- |
| `affected_stop_id` = `"0"`, `"abc"` (2 failures) | Returns `302` and logs a network-wide disruption (`stop_id=None`) | `routes/disruptions.py` uses `request.form.get("affected_stop_id", type=int) or None`, which silently drops `0` and non-integers to `None` | **Real Bug** (silent input drop) | Keep test failing; fix form parsing in `routes/disruptions.py` to return `400` when a non-empty value is not a valid positive integer |
| `tone` = `""`, `"   "`, `"casual"`, `"CRITICAL"` (4 failures) | Returns `302` and generates `"informational"` drafts | `services/disruption_service.py` (`regenerate_alerts`) explicitly coerces any value outside `("urgent", "informational")` to `"informational"` | **Intentional Fallback / Spec Gap** | Document the fallback in `specification.md` and update the test to assert `tone == "informational"`, or change the service to raise `Invalid` (`400`) |
| CLI `create-user Admin` (1 failure) | Exits `0` and creates user `'admin'` | `app/cli.py` runs `username = username.strip().lower()` before validating against `USERNAME_RE` | **Intentional Normalization / Spec Gap** | Document case-folding/trimming in `specification.md`, remove `"Admin"` from the invalid list, and assert `"Admin"` is persisted as `"admin"` |
___

## Step 2 — Mutation Test Proof

| Target File & Line | Deliberate Break | Observed Test Failure | Result After Undo |
| :--- | :--- | :--- | :--- |
| `services/disruption_service.py:41` (`clean_note`) | Changed `if len(note) > MAX_NOTE_LENGTH:` to `>=` | `test_accepts_boundary_driver_notes[note1]` (`"x" * 2000`) failed (`assert 400 == 302`); suite changed from `7 failed, 29 passed` to `8 failed, 28 passed` | Reverted `>=` back to `>`; `test_accepts_boundary_driver_notes[note1]` returned to `PASSED` (`7 failed, 29 passed`) |
| `app/cli.py:20` (`_check_password`) | Added `return` at the top of `_check_password` to bypass validation | `test_cli_rejects_passwords_under_12_chars[aaaaaaaaaaa]` (11-char password) failed (`assert 0 != 0`); suite changed from `7 failed, 29 passed` to `8 failed, 28 passed` | Reverted `app/cli.py` via `git checkout`; `test_cli_rejects_passwords_under_12_chars[aaaaaaaaaaa]` returned to `PASSED` (`7 failed, 29 passed`) |

___

## Test Coverage Report

**Command:** `pytest --cov=. --cov-report=term-missing`  
**Result:** `183 passed, 2 skipped, 7 xfailed` in `23.00s` (**93% total coverage** — 2,074 statements, 140 missed)

### Application Coverage Breakdown

| Module | Stmts | Miss | Cover | Missing Lines / Notes |
| :--- | :---: | :---: | :---: | :--- |
| `models/*` (`constants.py`, `transit.py`, `user.py`, `__init__.py`) | 101 | 0 | 100% | Full coverage |
| `app/timeutil.py`, `services/errors.py` | 25 | 0 | 100% | Full coverage |
| `app/security.py` | 160 | 6 | 96% | `79-80, 179, 183, 209, 236` |
| `routes/disruptions.py` | 57 | 2 | 96% | `25-26` (SSE broadcast failure fallback) |
| `services/state.py` | 25 | 1 | 96% | `32` |
| `routes/auth.py` | 42 | 2 | 95% | `34, 42` |
| `routes/dashboard.py` | 41 | 2 | 95% | `105-106` |
| `services/sse_service.py` | 94 | 5 | 95% | `70-71, 133, 139, 141` |
| `app/config.py` | 66 | 4 | 94% | `40-43` |
| `services/disruption_service.py` | 143 | 9 | 94% | `61, 70, 79, 254, 275, 280, 295, 304, 311` |
| `app/db.py` | 51 | 4 | 92% | `15, 20, 35-36` |
| `app/consistency.py` | 18 | 2 | 89% | `27-28` |
| `app/errors.py` | 18 | 2 | 89% | `12-13` |
| `app/__init__.py` | 38 | 5 | 87% | `33, 40-43, 46` |
| `services/ai_service.py` | 128 | 19 | 85% | `81-117, 183` (live LLM HTTP transport mocked by `fake_llm`) |
| `app/cli.py` | 39 | 7 | 82% | `49-55` (`set-password` CLI command not yet tested) |
| `run.py` | 7 | 7 | 0% | `1-12` (production WSGI entrypoint) |
| `seeds/seed_data.py` | 36 | 36 | 0% | `8-229` (standalone demo seed script) |
| **Total (including `tests/`)** | **2074** | **140** | **93%** | `test_boundaries_spec.py` & `test_routes_spec.py` at **100%** |

### Key Takeaways

* **Skipped (2):** Two concurrency tests in `tests/test_disruption_flow.py` (`lines 414, 425`) are intentionally skipped on SQLite because row-level locking (`SELECT ... FOR UPDATE`) is a no-op locally; they run against PostgreSQL 16 in CI.
* **Expected Failures (`XFAIL`, 7):** The 7 documented bug/spec-gap cases in `tests/test_boundaries_spec.py` (`affected_stop_id` `"0"`/`"abc"`, invalid `tone` values, and CLI username `"Admin"`) are tracked with `strict=True` so CI stays green while flagging when fixes land.
* **Primary Uncovered App Paths:** `app/cli.py` lines `49-55` (`set-password`) is the main untested operational path; `services/ai_service.py` lines `81-117` cover the external HTTP transport intentionally stubbed in unit/integration tests.

### Least-Covered File Analysis

**Question:** *Find the least-covered file. Is it untested because it is trivial, or because it is hard to test?*

| File | Coverage | Category | Why It Is Untested |
| :--- | :---: | :--- | :--- |
| `run.py` | 0% (0/7) | **Trivial** | Thin WSGI/CLI entrypoint (`app = create_app()`). Bypassed intentionally because `tests/conftest.py` calls `create_app({"TESTING": True})` directly. |
| `seeds/seed_data.py` | 0% (0/36) | **Trivial** | Standalone script that populates local Dublin demo data. Tests use the lightweight `world` fixture in `tests/conftest.py` instead. |
| `app/cli.py` | 82% (32/39) | **Easy-to-fix gap** | Lowest-covered core app module. Missed lines (`49-55`) are the `set-password` command, which is straightforward to test with `app.test_cli_runner()` (just like `create-user`). |
| `services/ai_service.py` | 85% (109/128) | **Hard to test** | Missed lines (`81-117`) are the live HTTP transport (`_call_llm`) to the external OpenAI-compatible API. Intentionally monkeypatched by `fake_llm` so the test suite stays fast, deterministic, and offline. |

**Conclusion:** Strictly by percentage, `run.py` and `seeds/seed_data.py` (both **0%**) are untested because they are **trivial** startup/demo scripts. Among core application logic, `app/cli.py` (**82%**) is simply an overlooked gap on `set-password`, while `services/ai_service.py` (**85%**) is genuinely **hard to test** directly due to external LLM network I/O.