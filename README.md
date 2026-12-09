# FocusLedger — Study Streak & Pomodoro Tracker

**Course:** Agile Software Engineering (SET 312) — Group 2 Capstone Project (Idea #10)  
**Architecture:** Zero-Database Python 3 Web Application + Browser Local Storage  
**Live Demo (Railway):** [https://focusledger-production-45a775e7.up.railway.app](https://focusledger-production-45a775e7.up.railway.app) *(Demo Login: `nour` / `study123`)*

---

## 1. Project Overview

Students frequently plan to study every day but lose momentum after a few days. **FocusLedger** helps university students build durable study habits by combining:

- **Personal Student Accounts (Zero Database):** Register and sign in with salted PBKDF2-HMAC-SHA256 password hashing and Bearer session tokens so each student has private courses, timers, streaks, tasks, and backups.
- **Course-linked 25-minute Pomodoro focus sessions** (plus optional 5-minute restorative breaks) with strict interruption rules (interrupted sessions earn **0 minutes**).
- **Daily per-course focus logs** grouped by course and credited consistently to the local calendar date on which the session started.
- **Configurable daily focus goals & streak tracking** enforcing the core business rule: a local calendar day qualifies only when the daily goal is met; missing a full day resets the current streak to zero; an ongoing day never prematurely resets yesterday's streak.
- **Collaborative study groups & weekly group challenges** with public/private invite codes, capacity caps, idempotent scoring, post-join eligibility cutoffs, and live member leaderboards.
- **Smart Planning, Gamification & Theme:** Distraction notes, weekly study statistics SVG chart, study task planner with priorities/deadlines, deduplicated in-app reminders, idempotent XP/achievement badges, filterable session history, Light/Dark mode toggle with interactive parallax theme, and portable JSON backups.

---

## 2. Technologies Used

- **Backend:** Python 3.9+ standard library (`http.server.ThreadingHTTPServer`, `json`, `zoneinfo`, `datetime`, `hashlib`, `hmac`, `secrets`, `unittest`). Zero mandatory third-party runtime packages.
- **Frontend:** Semantic HTML5, responsive CSS3 (Indigo/Violet/Sky Light & Dark themes), and Vanilla JavaScript (ES6+).
- **Persistence (Strictly No Database / No SQL):**
  - Server-side atomic JSON file storage (`data/store.json`).
  - Client-side Browser Local Storage (`localStorage`) for Bearer token, theme preference, active tab, selected course, and drift-free timer recovery.
- **Testing, Linting & CI/CD:** `pytest` + `pytest-cov` (80%+ coverage gate), Python `unittest`, executable Gherkin BDD runner (`features/run_bdd.py`), `ruff`, `flake8`, `pylint`, GitHub Actions CI (`.github/workflows/ci.yml`), Docker (`Dockerfile`), and live Railway deployment.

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
- **Python 3.9+** (Python 3.10+ recommended).
- *(Windows users only)* If your Python lacks system IANA time zones, run `pip install tzdata`.

### Launch the Application (Zero Runtime Dependencies)

```bash
cd FocusLedger
python app.py