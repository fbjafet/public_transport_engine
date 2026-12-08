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