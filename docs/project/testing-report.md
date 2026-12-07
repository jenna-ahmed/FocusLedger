# Quality Assurance & Testing Report

## 1. Test Strategy
Testing follows a three-layer pyramid matching SET 312 engineering standards:
1. **Static Validation & Linting:** Python bytecode compilation (`compileall`), `ruff`, and `flake8`.
2. **TDD Unit & Live HTTP Integration Tests (`tests/`):**
   * `tests/test_domain_rules.py` — 12 pure-domain unit tests (streak rules, midnight boundaries, time-zone switches, group challenge idempotency, XP/badges, reminders).
   * `tests/test_auth_and_storage.py` — 4 unit tests (PBKDF2 password hashing/verification, seeded demo accounts, atomic JSON read/write/export/import/reset).
   * `tests/test_api_integration.py` — 5 live HTTP integration suites (unauthenticated 401 guard, register/login/logout lifecycle, courses CRUD & archiving, Pomodoro start/notes/interrupt/complete/break, private/full/duplicate study groups, tasks, history filters, and backups).
3. **Gherkin BDD Acceptance Suite (`features/`):** 10 executable Gherkin scenarios across 3 `.feature` files verifying core business rules in plain domain language.

## 2. Executed Test Results

| Test Suite | Command | Total | Passed | Failed |
|---|---|---:|---:|---:|
| Python Syntax Validation | `python -m compileall -q src tests features app.py` | 14 files | 14 | 0 |
| TDD Domain Unit Tests | `python -m unittest tests/test_domain_rules.py -v` | 12 | 12 | 0 |
| Auth & JSON Storage Unit Tests | `python -m unittest tests/test_auth_and_storage.py -v` | 4 | 4 | 0 |
| Live HTTP Integration Tests | `python -m unittest tests/test_api_integration.py -v` | 5 suites | 5 | 0 |
| Gherkin BDD Scenarios | `python features/run_bdd.py` | 10 scenarios | 10 | 0 |

## 3. Rubric Compliance Checklist

| Rubric Criterion | Expected Result | Implementation | Verification |
|---|---|---|---|
| Working Product (4 MVP Epics) | Pomodoro 25m/5m, daily course log, goal streak, study groups & weekly challenge | `src/domain/rules.py`, `src/server.py`, `src/templates/index.html` | **PASS** |
| Key Rule Enforced | Goal-met day advances streak; missed day resets to 0; interrupted = 0 | `compute_streak()`, `is_eligible_completed_session()` | **PASS** |
| Personal Accounts (Zero DB) | Salted PBKDF2 hashing + Bearer tokens in JSON & Local Storage | `src/storage/json_store.py`, `src/server.py`, `src/static/js/app.js` | **PASS** |
| Backlog ≥15 (>16 required) | 20 INVEST stories (`SSPT-5`–`SSPT-24`) with Given-When-Then AC & points | `docs/project/user-stories.md` | **PASS** |
| TDD & ≥5 Gherkin Scenarios | 21 unit/integration tests + 10 passing Gherkin scenarios | `tests/`, `features/` | **PASS** |
| CI Pipeline & Docker (CD) | GitHub Actions (`ruff`, `flake8`, `pytest-cov` 80% gate, BDD) + `Dockerfile` | `.github/workflows/ci.yml`, `Dockerfile` | **PASS** |
| Responsible AI Log & Retros | `docs/ai-log.md` + `sprint-1..4-review.md` + `retro-1..4.md` + `feedback.md` | `docs/` | **PASS** |
