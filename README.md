# FocusLedger — Study Streak & Pomodoro Tracker

**Course:** Agile Software Engineering (SET 312) — Group 2 Capstone Project (Idea #10)  
**Architecture:** Zero-Database Python 3 Web Application + Browser Local Storage  
**Live Deployed URL:** *(Add your Render.com public URL here after deployment)*

---

## 1. Project Overview

Students frequently plan to study every day but lose momentum after a few days. **FocusLedger** helps university students build durable study habits by combining:

* **Personal Student Accounts (Zero Database):** Register and sign in with salted PBKDF2-HMAC-SHA256 password hashing and Bearer session tokens so each student has private courses, timers, streaks, tasks, and backups.
* **Course-linked 25-minute Pomodoro focus sessions** (plus optional 5-minute restorative breaks) with strict interruption rules (interrupted sessions earn **0 minutes**).
* **Daily per-course focus logs** grouped by course and credited consistently to the local calendar date on which the session started.
* **Configurable daily focus goals & streak tracking** enforcing the core business rule: a local calendar day qualifies only when the daily goal is met; missing a full day resets the current streak to zero; an ongoing day never prematurely resets yesterday's streak.
* **Collaborative study groups & weekly group challenges** with public/private invite codes, capacity caps, idempotent scoring, post-join eligibility cutoffs, and live member leaderboards.
* **Smart Planning, Gamification & Theme:** Distraction notes, weekly study statistics SVG chart, study task planner with priorities/deadlines, deduplicated in-app reminders, idempotent XP/achievement badges, filterable session history, Light/Dark mode toggle with interactive parallax theme, and portable JSON backups.

---

## 2. Technologies Used

* **Backend:** Python 3.9+ standard library (`http.server.ThreadingHTTPServer`, `json`, `zoneinfo`, `datetime`, `hashlib`, `hmac`, `secrets`, `unittest`). Zero mandatory third-party runtime packages.
* **Frontend:** Semantic HTML5, responsive CSS3 (Indigo/Violet/Sky Light & Dark themes), and Vanilla JavaScript (ES6+).
* **Persistence (Strictly No Database / No SQL):**
  * Server-side atomic JSON file storage (`data/store.json`).
  * Client-side Browser Local Storage (`localStorage`) for Bearer token, theme preference, active tab, selected course, and drift-free timer recovery.
* **Testing, Linting & CI/CD:** `pytest` + `pytest-cov` (80%+ coverage gate), Python `unittest`, executable Gherkin BDD runner (`features/run_bdd.py`), `ruff`, `flake8`, `pylint`, GitHub Actions CI (`.github/workflows/ci.yml`), and Docker (`Dockerfile`).

---

## 3. Demo Test Accounts (Synthetic Data Only)

On first run, `data/store.json` is automatically seeded with three synthetic student accounts (all share password **`study123`**), or you can click **Create Account** to register a brand-new student profile:

| Username | Password | Display Name | Notes |
|---|---|---|---|
| `nour` | `study123` | Nour Ahmed | 3 courses, 2-day active streak, owner of *SET 312 Agile Sprint Squad* |
| `youssef` | `study123` | Youssef Hassan | Member of *SET 312 Agile Sprint Squad* |
| `salma` | `study123` | Salma Khaled | Owner of *Algorithms Deep-Work Circle* & private *Capstone Honors Study Room* (`HONORS26`) |

---

## 4. Installation & Running Locally

### Prerequisites
* **Python 3.9+** (Python 3.10+ recommended).
* *(Windows users only)* If your Python lacks system IANA time zones, run `pip install tzdata`.

### Launch the Application (Zero Runtime Dependencies)

```bash
cd study-streak-pomodoro-tracker
python app.py
```

Open **`http://127.0.0.1:8000`** in your browser.

### Run with Docker (CD)

```bash
docker build -t focusledger .
docker run -p 8000:8000 focusledger
```

### Run All Automated Tests & Linters

```bash
# Optional: install dev/CI tools
pip install -r requirements.txt

# 1. TDD Unit & Live HTTP Integration Tests (21 tests, zero-dependency unittest)
python -m unittest discover -s tests -v

# 2. Run with pytest + 80% coverage gate (same as GitHub Actions CI)
pytest --cov=src --cov-report=term-missing --cov-fail-under=80 -v

# 3. Gherkin BDD Feature Suite (10 scenarios across 3 .feature files)
python features/run_bdd.py

# 4. Linters
ruff check src tests features app.py
flake8 src tests features app.py --max-line-length=120 --ignore=E501,W503
```

---

## 5. Project Folder Structure

```text
study-streak-pomodoro-tracker/
├── app.py                                # Root launcher
├── Dockerfile                            # Containerized deployment (Render/Docker)
├── README.md                             # Setup, demo accounts, and test guide
├── requirements.txt                      # Optional CI/dev tools (0 runtime deps)
├── .gitignore
├── .github/workflows/ci.yml              # GitHub Actions CI (ruff, flake8, pytest-cov 80%, BDD)
├── src/
│   ├── server.py                         # ThreadingHTTPServer + Bearer-protected REST API
│   ├── domain/rules.py                   # Pure deterministic business rules
│   ├── storage/json_store.py             # Atomic JSON storage + PBKDF2 hashing
│   ├── templates/index.html              # Responsive SPA with Sign In/Register & 5 tabs
│   └── static/css/styles.css             # Light/Dark Indigo/Violet/Sky theme
│   └── static/js/app.js                  # Vanilla JS client + Local Storage + parallax
├── tests/
│   ├── test_domain_rules.py              # 12 TDD unit tests
│   ├── test_auth_and_storage.py          # 4 PBKDF2 & JSON storage unit tests
│   └── test_api_integration.py           # 5 live HTTP integration suites (Bearer auth)
├── features/
│   ├── pomodoro_streak.feature           # 5 Gherkin scenarios
│   ├── study_groups.feature              # 3 Gherkin scenarios
│   ├── planning_gamification.feature     # 2 Gherkin scenarios
│   ├── steps/bdd_steps.py                # Executable step definitions
│   └── run_bdd.py                        # Zero-dependency Gherkin runner
└── docs/
    ├── ai-log.md                         # Responsible AI usage & verification log
    └── project/
        ├── vision.md
        ├── definition-of-done.md
        ├── user-stories.md               # 20 INVEST stories (SSPT-5..SSPT-24) + traceability
        ├── estimation-and-forecast.md
        ├── feedback.md
        ├── testing-report.md
        ├── sprint-1-review.md .. sprint-4-review.md
        └── retro-1.md .. retro-4.md
```
