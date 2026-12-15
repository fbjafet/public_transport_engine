___

## Bandit Security Scan Triage (`-ll`: Medium & High Severity)

**Command:** `bandit -r . -x ./.venv,./tests -ll`  
**Scope Scanned:** 112,621 lines of code  
**Metrics:** `High: 8` | `Medium: 9` | `Low: 386` (filtered out by `-ll`) — **17 findings shown**

| Bandit ID | Rule | Severity / Confidence | Count | Location(s) | Action Needed? | Triage & Next Step |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **B113** | `request_without_timeout` | Medium / Low | 1 | `services/ai_service.py:82` | **Verify (Likely False Positive)** | Line 97 already passes `timeout=_setting("LLM_TIMEOUT_SECONDS")`. Bandit flags it at *Low* confidence only because it cannot statically guarantee `_setting(...)` never returns `None`. Confirm `LLM_TIMEOUT_SECONDS` always resolves to a positive number in `app/config.py`, then either cast to `float(...)` or document as a false positive. |
| **B602** | `subprocess_popen_with_shell_equals_true` | High / High | 1 | `venv/Lib/site-packages/pip/_internal/commands/configuration.py:248` | **No action** | Third-party `pip` code scanned because `./venv` (dotless) was not excluded. |
| **B411** | `blacklist` (`xmlrpc.client` / `xmlrpclib`) | High / High | 5 | `venv/Lib/site-packages/pip/` (`commands/search.py:7`, `network/xmlrpc.py:5,13`, `_vendor/distlib/compat.py:41,77`) | **No action** | Third-party `pip` and vendored `distlib` inside unexcluded `./venv`. |
| **B202** | `tarfile_unsafe_members` | High / High | 2 | `venv/Lib/site-packages/pip/` (`utils/unpacking.py:254`, `_vendor/distlib/util.py:1307`) | **No action** | Third-party `pip` and vendored `distlib` inside unexcluded `./venv`. |
| **B102** | `exec_used` | Medium / High | 4 | `venv/Lib/site-packages/pip/_vendor/` (`pkg_resources/__init__.py:1714,1725`, `pygments/formatters/__init__.py:103`, `pygments/lexers/__init__.py:154`) | **No action** | Third-party vendored `pkg_resources` and `pygments` inside unexcluded `./venv`. |
| **B301** | `blacklist` (`pickle.loads`) | Medium / High | 1 | `venv/Lib/site-packages/pip/_vendor/rich/style.py:471` | **No action** | Third-party vendored `rich` inside unexcluded `./venv`. |
| **B108** | `hardcoded_tmp_directory` | Medium / Medium | 1 | `venv/Lib/site-packages/pip/_vendor/platformdirs/unix.py:184` | **No action** | Third-party vendored `platformdirs` inside unexcluded `./venv`. |
| **B604** | `any_other_function_with_shell_equals_true` | Medium / Low | 1 | `venv/Lib/site-packages/pip/_internal/commands/completion.py:130` | **No action** | False positive on `str.format(shell=...)` inside third-party `pip` in `./venv`. |
| **B608** | `hardcoded_sql_expressions` | Medium / Low | 1 | `venv/Lib/site-packages/pip/_internal/utils/pylock.py:298` | **No action** | False positive on an f-string error message (`"select ... from"`) inside third-party `pip` in `./venv`. |

### Key Takeaway
* **16 of 17** Medium/High findings come from an extra virtual environment directory (`./venv`) that was not covered by `-x ./.venv,./tests`.
* Only **1 finding (`B113` in `services/ai_service.py:82`)** is in application code, and it is a Low-confidence false positive because a timeout is already configured.
* Re-run with both virtual environments excluded for a clean application-only baseline: `bandit -r . -x ./.venv,./venv,./tests -ll`

---

## Semgrep Security Scan Triage (`--config=auto`)

**Command:** `MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd):/src" semgrep/semgrep semgrep --config=auto`  
**Scope Scanned:** 75 git-tracked files (~99.6% parsed; 1 file >1 MB and 13 `.semgrepignore` files skipped)  
**Metrics:** `490 rules run` | `18 findings` (`18 blocking`)

| Semgrep Rule ID | Severity / Status | Count | Location(s) | Action Needed? | Triage & Next Step |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **`github-actions-mutable-action-tag`** (`yaml.github-actions.security...`) | Blocking | 4 | `.github/workflows/ci.yml:20,21,45,46` (`actions/checkout@v4`, `actions/setup-python@v5`) | **Yes (Real — Supply-Chain Hardening)** | Mutable version tags (`@v4`, `@v5`) can be silently repointed upstream. Pin each action to its full 40-character commit SHA (with a trailing `# v4` / `# v5` comment for readability) in `.github/workflows/ci.yml`. |
| **`django-no-csrf-token`** (`python.django.security...`) | Blocking | 6 | `templates/base.html:23`, `templates/dashboard.html:20`, `templates/disruption_detail.html:27,36,59`, `templates/login.html:8` | **No action (False Positive)** | Django-specific rule checking for `{% csrf_token %}`. This app uses Flask/Jinja2 and already includes `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">` in every flagged form (verified by `test_access_control.py` and `test_auth.py`). |
| **`formatted-sql-query`** (`python.lang.security.audit...`) | Blocking | 4 | `tools/check_db.py:102,117,122,140` (`PRAGMA table_info`, `index_list`, `index_info`, `foreign_key_list`) | **No action (False Positive / Dev Tool)** | `tools/check_db.py` is an offline developer inspection script, not reachable via HTTP. SQLite `PRAGMA` statements cannot use bind parameters for identifiers, and table/index names come from `sqlite_master` / `PRAGMA index_list`, not user input. *(Optional cleanup: quote `name` on line 122 using the same helper as `quoted`.)* |
| **`sqlalchemy-execute-raw-query`** (`python.sqlalchemy.security...`) | Blocking (High) | 4 | `tools/check_db.py:102,117,122,140` | **No action (Duplicate False Positive)** | Duplicate alert firing on the exact same 4 SQLite `PRAGMA` lines in the offline `tools/check_db.py` script. Not exposed to untrusted input. |

### Key Takeaways
* **Zero real vulnerabilities in application runtime code (`app/`, `models/`, `routes/`, `services/`, `templates/`).**
* **14 of 18** findings are false positives: 6 from a Django CSRF rule misapplied to Flask/Jinja2 templates (which already emit CSRF tokens), and 8 (4 lines flagged by 2 overlapping rules) from SQLite `PRAGMA` inspection queries in the offline developer script `tools/check_db.py`.
* **4 of 18** findings are real, actionable CI hardening items in `.github/workflows/ci.yml` — pinning `actions/checkout` and `actions/setup-python` to full commit SHAs resolves all real Semgrep findings.

___

## pip-audit Dependency Vulnerability Triage

**Command:** `pip-audit -r requirements.txt` (and `-f json -o security/pip-audit-before.json`)  
**Scope Scanned:** Runtime dependencies listed in `requirements.txt`  
**Metrics:** `0 known vulnerabilities found`

| Package | Vulnerability ID | Severity | Count | Action Needed? | Triage & Next Step |
| :--- | :--- | :--- | :---: | :--- | :--- |
| *(All packages in `requirements.txt`)* | None | None | 0 | **No action** | All pinned runtime dependencies passed with no known CVEs or advisory matches. |

### Key Takeaways
* **Zero known vulnerabilities** were detected across the production runtime dependencies in `requirements.txt`.
* Baseline JSON output was saved to `security/pip-audit-before.json` for audit tracking.
* *(Optional)* Run `pip-audit -r requirements.txt -r requirements-dev.txt` if you also want to verify development/testing dependencies.

___

# Security Report — Public Transport Engine

Scanned 9–15 Dec 2026. Tools: Bandit 1.9.4, Semgrep (`--config=auto` via Docker `semgrep/semgrep:latest`), pip-audit.

## Summary

| Tool | Before | After |
|---|---|---|
| Bandit HIGH | 0 *(8 in unexcluded `./venv`)* | 0 |
| Bandit MEDIUM | 1 *(+8 in unexcluded `./venv`)* | 0 *(1 justified via `# nosec B113`)* |
| Bandit LOW | 0 *(386 in unexcluded `./venv`)* | 0 |
| Semgrep (Docker) | 18 *(4 real, 14 false positives)* | 14 *(0 real, 14 documented false positives)* |
| pip-audit | 0 | 0 |

## Findings

### B113 — request_without_timeout — MEDIUM (Low confidence) — services/ai_service.py:82
**False positive (justified).** Line 97 already passes `timeout=_setting("LLM_TIMEOUT_SECONDS")`. Bandit flags it at low confidence because it cannot statically verify that `_setting(...)` never returns `None`. In `app/config.py`, `LLM_TIMEOUT_SECONDS` is loaded via `_int("LLM_TIMEOUT_SECONDS", 15)`, which always resolves to an integer (default `15`).
**Fixed / Documented:** added scoped `# nosec B113` comment on `services/ai_service.py:82` referencing `Config.LLM_TIMEOUT_SECONDS`. Re-ran `bandit -r . -x ./.venv,./venv,./tests -ll` (0 High, 0 Medium) and saved `security/bandit-after.json`. Commit `"Harden CI workflow, document Bandit B113, and add security audit report`.

### Bandit (Multiple IDs) — Third-party pip vendor findings — HIGH / MEDIUM / LOW — ./venv/Lib/site-packages/pip/
**Not in application code.** The initial scan (`bandit -r . -x ./.venv,./tests`) reported 402 findings (8 High: `B202`, `B411`, `B602`; 8 Medium: `B102`, `B108`, `B301`, `B604`, `B608`; 386 Low: `B101`, `B105`, `B110`, `B311`, `B403`, `B404`, `B603`, `B607`) because an extraneous dotless `./venv` directory was scanned alongside application code.
**Fixed:** updated scan exclusions to `-x ./.venv,./venv,./tests` and verified `venv/` is not tracked by Git.

### Semgrep — github-actions-mutable-action-tag — BLOCKING — .github/workflows/ci.yml:20, 21, 45, 46
**Real (CI supply-chain hardening).** Four steps referenced mutable major-version tags (`actions/checkout@v4` and `actions/setup-python@v5`), which can be silently repointed upstream.
**Fixed:** pinned both actions to full 40-character commit SHAs verified via `git ls-remote`:
- `actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4`
- `actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5`

Semgrep findings in `.github/workflows/ci.yml` dropped from 4 to 0; saved `security/semgrep-after.json`. Commit `"Harden CI workflow, document Bandit B113, and add security audit report."

### Semgrep — django-no-csrf-token — BLOCKING — templates/base.html:23, templates/dashboard.html:20, templates/disruption_detail.html:27,36,59, templates/login.html:8
**Not a vulnerability here (6 false positives).** This rule checks for Django's `{% csrf_token %}` tag. This application uses Flask/Jinja2 and already includes `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">` in every flagged form, verified by `tests/test_access_control.py` and `tests/test_auth.py`.
**Action:** none. Documented rather than suppressed.

### Semgrep — formatted-sql-query & sqlalchemy-execute-raw-query — BLOCKING — tools/check_db.py:102, 117, 122, 140
**Not a vulnerability here (8 false positives — 4 lines flagged by 2 overlapping rules).** `tools/check_db.py` is an offline developer inspection script, not reachable via HTTP. SQLite `PRAGMA` statements (`table_info`, `index_list`, `index_info`, `foreign_key_list`) cannot use bind parameters for identifiers, and all table/index names come from `sqlite_master` / `PRAGMA index_list`, not user input.
**Action:** none. Documented rather than suppressed.

### pip-audit — requirements.txt
**No known vulnerabilities found.** `pip-audit -r requirements.txt` returned 0 CVEs both before and after remediation (`security/pip-audit-before.json` and `security/pip-audit-after.json`).
**Action:** none. Dependencies remain pinned in `requirements.txt`.

---
## Baseline and after

| Tool | Baseline Artifact & Result | Remediation Applied | After Artifact & Result |
| :--- | :--- | :--- | :--- |
| **Bandit** | `security/bandit-before.json` — 1 Medium (`B113` in `services/ai_service.py:82`), 0 High, 0 Low *(after excluding `./venv`)* | Added scoped `# nosec B113` on `services/ai_service.py:82` (justified by `Config.LLM_TIMEOUT_SECONDS`, default `15s`) and excluded `./venv` | `security/bandit-after.json` — 0 High, 0 Medium, 0 Low *(1 line skipped via `# nosec`)* |
| **Semgrep (Docker)** | `security/semgrep-before.json` — 18 findings *(4 real in `.github/workflows/ci.yml`, 14 false positives)* | Pinned `actions/checkout` and `actions/setup-python` to full 40-character commit SHAs in `.github/workflows/ci.yml` | `security/semgrep-after.json` — 14 findings *(0 real, 14 documented false positives)* |
| **pip-audit** | `security/pip-audit-before.json` — 0 known vulnerabilities | None required (`requirements.txt` dependencies clean) | `security/pip-audit-after.json` — 0 known vulnerabilities |

```bash
mkdir -p security

# Baseline scans
bandit -r . -x ./.venv,./venv,./tests -f json -o security/bandit-before.json
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd):/src" semgrep/semgrep semgrep --config=auto --json -o security/semgrep-before.json
pip-audit -r requirements.txt -f json -o security/pip-audit-before.json

# ... remediate (pin GitHub Actions SHAs in .github/workflows/ci.yml; document B113 in services/ai_service.py) ...

# Post-remediation scans
bandit -r . -x ./.venv,./venv,./tests -f json -o security/bandit-after.json
MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd):/src" semgrep/semgrep semgrep --config=auto --json -o security/semgrep-after.json
pip-audit -r requirements.txt -f json -o security/pip-audit-after.json
```

