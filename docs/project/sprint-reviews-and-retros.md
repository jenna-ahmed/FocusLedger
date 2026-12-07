# Sprint Reviews, Retrospectives & Role Rotation Log

## Role Rotation (Per SET 312 Project Brief)
* **Sprints 0–2:** Member 1 = Product Owner (PO), Member 2 = Scrum Master (SM), All members = Developers.
* **Sprints 3–4 (Rotated at start of Sprint 3):** Member 3 = Product Owner (PO), Member 4 = Scrum Master (SM), All members = Developers.

---

## Sprint 1 — Walking Skeleton
* **Sprint Goal:** Deliver an end-to-end course-linked 25-minute Pomodoro timer with interruption handling and automated CI.
* **Review Outcome:** `SSPT-5`, `SSPT-6`, `SSPT-7`, `SSPT-18`, `SSPT-19` accepted by PO. GitHub Actions CI running syntax checks and unit tests on PRs.
* **Retrospective (Start / Stop / Continue):**
  * *Start:* Writing pure-function domain tests before wiring HTTP routes.
  * *Stop:* Hardcoding local browser clock assumptions in timer countdowns.
  * *Continue:* Short 3x/week stand-up check-ins.
  * *Action Item:* Derive timer remaining seconds strictly from persisted UTC `started_at` timestamps.

## Sprint 2 — Progress, Streaks & CD
* **Sprint Goal:** Enforce the key streak rule with midnight/timezone edge cases, 5+ passing Gherkin scenarios, and Docker packaging.
* **Review Outcome:** `SSPT-9`, `SSPT-10`, `SSPT-17` accepted. 5 Gherkin scenarios passing; `Dockerfile` verified.
* **Retrospective:**
  * *Start:* Storing `credited_date` and `credited_timezone` on each session at start time so timezone travel never duplicates days.
  * *Stop:* Mixing UTC dates with user-local dates in aggregations.
  * *Continue:* Reviewing PRs against the Definition of Done checklist.

## Sprint 3 — MVP Complete & User Validation
* **Sprint Goal:** Complete study groups and weekly group challenges, rotate PO/SM, and collect feedback from ≥3 real users.
* **Review Outcome:** All 4 mandatory MVP epics live and accepted (`SSPT-12`, `SSPT-13`, `SSPT-20`). Collected feedback from 3 university students (logged in `feedback.md`).
* **Retrospective:**
  * *Start:* Adding a "Complete Now (Demo)" button for live 10-minute capstone demonstrations without weakening real timer enforcement.
  * *Stop:* Deleting courses that have historical study minutes (switch to archiving).
  * *Continue:* Keeping zero-database architecture fast and portable.

## Sprint 4 — Improve & Release v1.0
* **Sprint Goal:** Address all user feedback, deliver stretch enhancements (weekly chart, distraction notes, tasks/reminders, XP/badges, JSON backup), and tag `v1.0`.
* **Review Outcome:** All 18 stories accepted; 17 automated unit/integration tests and 10 Gherkin BDD scenarios passing cleanly.
* **Final Retrospective Lesson:** Enforcing strict separation between pure domain rules (`src/domain/rules.py`) and HTTP/storage layers made TDD, BDD, and midnight/timezone debugging dramatically faster and eliminated regressions.
