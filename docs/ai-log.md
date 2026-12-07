# Responsible AI Usage Log (`docs/ai-log.md`)

This log documents where AI coding assistants were used during the **FocusLedger (Study Streak & Pomodoro Tracker)** project, following the SET 312 Lab 8 responsible AI guidelines. No personal student records, passwords, API keys, or sensitive teammate data were ever shared with AI tools. Every AI-assisted artifact was manually read, tested, and verified by the committing developer.

| Date | Member | Agile / Engineering Task | What We Checked & Changed Manually |
|---|---|---|---|
| 2026-12-06 | Member 1 (PO) | Drafted Given-When-Then acceptance criteria and edge cases for `SSPT-17` through `SSPT-24` | Verified every story against INVEST criteria and the professor's key streak rule; adjusted midnight crediting wording to anchor on session start date. |
| 2026-12-07 | Member 1 (Dev) | Brainstormed time-zone and midnight-transition unit test cases in `tests/test_domain_rules.py` | Executed all 12 tests locally; verified `Africa/Cairo` (UTC+2) and `America/New_York` switch does not duplicate qualifying days. |
| 2026-12-07 | Member 2 (SM) | Drafted PBKDF2-HMAC-SHA256 helper structure (`hash_password`, `verify_password`) and `tests/test_auth_and_storage.py` | Verified Python standard library `hashlib.pbkdf2_hmac` and `hmac.compare_digest` signatures against official Python 3.10 docs; confirmed zero external DB dependencies. |
| 2026-12-08 | Member 3 (PO) | Diagnosed HTTP 401 failures in `tests/test_api_integration.py` after adding Bearer token middleware to `src/server.py` | Updated `setUpClass` to authenticate seeded demo users (`nour`, `youssef`, `salma`) and added explicit 401/register/login/logout assertions; re-ran full suite to 100% pass. |
| 2026-12-08 | Member 4 (SM) | Generated initial CSS variables for Dark Mode and mouse-parallax gradient background | Audited color contrast for readability, removed footer text per team review, and verified responsive layout at 375px mobile and 1440px desktop viewports. |
| 2026-12-09 | Member 5 (CI/CD) | Drafted GitHub Actions workflow (`.github/workflows/ci.yml`) with `ruff`, `flake8`, `pytest-cov` (80% gate), and `Dockerfile` | Ran `compileall`, `unittest`, and `features/run_bdd.py` locally; verified Docker container includes `tzdata` for IANA zoneinfo support on Linux. |
