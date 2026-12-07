# Product Backlog — 20 Complete INVEST User Stories

All **12 original user stories** (`SSPT-5` through `SSPT-16`, 76 story points) from the Week 4 baseline are preserved with their original IDs, intent, and Fibonacci estimates. **6 additional meaningful user stories** (`SSPT-17` through `SSPT-22`, 20 story points) were engineered to cover missing MVP and operational needs, bringing the backlog to **20 stories (104 story points)**.

---

## Epic 1: Study Sessions

### SSPT-5 — Create and manage courses
* **Role:** Student | **Priority:** High | **Story Points:** 5 | **Release:** MVP
* **Story:** As a student, I want to create and manage my courses so that I can organize my study sessions and track my progress for each course.
* **Acceptance Criteria:**
  * **Given** I am on the Focus Timer page, **when** I submit a valid course code and course name, **then** the course is added to my course list and becomes selectable in the timer.
  * **Given** a required course code or name is missing, **when** I submit the form, **then** no course is created and field-level validation messages are displayed.
  * **Given** a course code already exists in my list, **when** I submit a duplicate code (case-insensitive), **then** the duplicate is prevented with a clear error message.

### SSPT-6 — Start a Pomodoro session
* **Role:** Student | **Priority:** Critical | **Story Points:** 3 | **Release:** MVP
* **Story:** As a student, I want to start a 25-minute Pomodoro session linked to a selected course so that I can focus on studying and track my time for that course.
* **Acceptance Criteria:**
  * **Given** I have selected an active course, **when** I click **Start 25m Focus Session**, **then** a 25:00 timer starts and is linked to that course.
  * **Given** no course is selected, **when** I click **Start 25m Focus Session**, **then** the timer does not start and an inline error prompts me to select a course.
  * **Given** the timer reaches 00:00 without interruption, **when** completed, **then** the session is marked `Completed` and 25 focus minutes are credited.
  * **Given** the browser is refreshed during an active session, **when** reloaded, **then** remaining time is derived from the persisted `started_at` UTC timestamp without drift.

### SSPT-7 — Interrupt a Pomodoro session
* **Role:** Student | **Priority:** High | **Story Points:** 5 | **Release:** MVP
* **Story:** As a student, I want to interrupt an active Pomodoro session so that incomplete sessions are not counted as completed focus time.
* **Acceptance Criteria:**
  * **Given** a focus session is running, **when** I click **Interrupt Session** and confirm, **then** the session stops with status `Interrupted`.
  * **Then** the interrupted session contributes **0 sessions** and **0 focus minutes** to daily logs, daily goals, streaks, weekly charts, group challenges, and XP.
  * **Given** no session is running, **when** an interrupt request is sent, **then** no state changes and an error message indicates no active session exists.

### SSPT-8 — Add distraction notes
* **Role:** Student | **Priority:** Low | **Story Points:** 5 | **Release:** Stretch
* **Story:** As a student, I want to record distractions during my study sessions so that I can identify what affects my concentration.
* **Acceptance Criteria:**
  * **Given** a focus session is active, **when** I save a non-empty distraction note (1–280 chars), **then** it is stored with the session and timestamp.
  * **Given** the note is blank or exceeds 280 characters, **when** submitted, **then** validation rejects it and nothing is saved.
  * **Given** I inspect past sessions in History & Data, **when** viewing a session with notes, **then** notes appear in chronological order.

### SSPT-18 — Take a 5-minute Pomodoro break after a focus session *(New)*
* **Role:** Student | **Priority:** High | **Story Points:** 3 | **Release:** MVP
* **Story:** As a student, I want to start a 5-minute break timer after completing a 25-minute focus session so that I follow the complete Pomodoro cycle without inflating my credited study time.
* **Acceptance Criteria:**
  * **Given** I complete a 25-minute focus block or select `5m Break`, **when** I start a break, **then** a 05:00 break timer runs without requiring a course link.
  * **Given** a 5-minute break completes, **when** daily totals, streaks, group challenges, and XP are calculated, **then** the break contributes 0 focus minutes and 0 focus sessions.

### SSPT-19 — Edit, archive, or remove courses while preserving study history *(New)*
* **Role:** Student | **Priority:** Medium | **Story Points:** 3 | **Release:** MVP
* **Story:** As a student, I want to edit or remove courses while keeping historical focus totals intact so that I can keep my course list organized across terms without losing past analytics.
* **Acceptance Criteria:**
  * **Given** an existing course, **when** I edit its code, name, or tag color to valid non-duplicate values, **then** the changes persist immediately.
  * **Given** a course has historical sessions, **when** I click **Remove**, **then** the course is archived (excluded from new timer selection) while all historical focus minutes remain intact; courses with zero sessions are permanently deleted.

---

## Epic 2: Progress Tracking

### SSPT-9 — View daily focus time per course
* **Role:** Student | **Priority:** Critical | **Story Points:** 8 | **Release:** MVP
* **Story:** As a student, I want to view my daily focus time for each course so that I can monitor how much time I spend studying each subject.
* **Acceptance Criteria:**
  * **Given** I completed Pomodoro sessions for multiple courses on a local calendar date, **when** I view Daily Focus per Course, **then** focus minutes are grouped by course and sum to the exact eligible daily total.
  * **Given** no eligible sessions exist for the selected date, **when** viewed, **then** an explicit empty-state message is shown.
  * **Given** a completed session crosses midnight, **when** credited, **then** all 25 minutes are credited to the local date on which the session started.

### SSPT-10 — Track my study streak
* **Role:** Student | **Priority:** Critical | **Story Points:** 8 | **Release:** MVP
* **Story:** As a student, I want to track my study streak based on achieving my daily focus goal so that I can stay consistent with my study habits.
* **Acceptance Criteria:**
  * **Given** my daily goal is met via uninterrupted 25-minute sessions on a local calendar day, **when** evaluated, **then** that day qualifies and advances my streak by 1 day.
  * **Given** a full local calendar day is missed, **when** the next day is evaluated, **then** the current streak resets to 0.
  * **Given** today is still in progress and the daily goal is not yet met, **when** viewed, **then** an active streak from yesterday is preserved until local midnight.
  * **Given** interrupted sessions occur, **when** evaluated, **then** they contribute 0 toward the daily goal.

### SSPT-11 — View weekly study statistics
* **Role:** Student | **Priority:** Medium | **Story Points:** 8 | **Release:** Stretch
* **Story:** As a student, I want to view my weekly study statistics in a chart so that I can understand my study progress over time.
* **Acceptance Criteria:**
  * **Given** completed sessions exist in the selected Monday–Sunday local week, **when** I open Progress & Streak, **then** a bar chart displays eligible focus minutes per day.
  * **Given** no completed sessions exist in the selected week, **when** viewed, **then** an empty-state message is displayed.

### SSPT-17 — Configure daily focus goal and local time zone *(New)*
* **Role:** Student | **Priority:** High | **Story Points:** 3 | **Release:** MVP
* **Story:** As a student, I want to configure my daily focus session goal and local IANA time zone so that my streak matches my study target and evaluates midnight accurately in my region.
* **Acceptance Criteria:**
  * **Given** I enter a daily goal between 1 and 12 and a valid IANA time zone, **when** I save preferences, **then** the settings persist and update streak/midnight calculations.
  * **Given** an invalid time zone or out-of-range goal is submitted, **when** saved, **then** validation rejects the change with a clear error message.
  * **Given** I change time zones after completing past sessions, **when** streaks are re-evaluated, **then** historical sessions retain their original `credited_date` without duplicating days.

### SSPT-21 — Review session history and filter by course or status *(New)*
* **Role:** Student | **Priority:** Medium | **Story Points:** 3 | **Release:** Stretch
* **Story:** As a student, I want to review my past completed and interrupted sessions filtered by course or status so that I can audit my focus consistency and distraction patterns.
* **Acceptance Criteria:**
  * **Given** recorded sessions exist, **when** I filter History & Data by course and/or status (`Completed`, `Interrupted`), **then** only matching sessions display in reverse-chronological order with credited minutes and distraction notes.

---

## Epic 3: Study Groups

### SSPT-12 — Create or join a study group
* **Role:** Student | **Priority:** High | **Story Points:** 5 | **Release:** MVP
* **Story:** As a student, I want to create or join a study group so that I can study and stay motivated with other students.
* **Acceptance Criteria:**
  * **Given** valid group details, **when** I create a group, **then** it appears in My Study Groups with me as owner.
  * **Given** an open public group exists, **when** I click **Join Group**, **then** I become a member.
  * **Given** I already belong to a group, **when** I attempt to join again, **then** duplicate membership is rejected (HTTP 409).
  * **Given** a group is private without a matching invite code, or full, **when** I attempt to join, **then** access is denied (HTTP 403) with an explanatory message.

### SSPT-13 — Participate in weekly group challenges
* **Role:** Study-group member | **Priority:** High | **Story Points:** 8 | **Release:** MVP
* **Story:** As a study-group member, I want to participate in weekly study challenges with my group so that I can improve my study consistency through teamwork.
* **Acceptance Criteria:**
  * **Given** an active weekly challenge, **when** a member completes an eligible 25-minute focus session after their `joined_at` timestamp, **then** 25 minutes are added once to the group total.
  * **Given** a session is interrupted or occurred before the member joined, **when** recalculated, **then** it contributes 0 minutes.
  * **Given** duplicate completion events exist for the same session ID, **when** recalculated, **then** the session is counted at most once.

### SSPT-20 — Leave a study group and view member challenge leaderboard *(New)*
* **Role:** Study-group member | **Priority:** Medium | **Story Points:** 5 | **Release:** Stretch
* **Story:** As a study-group member, I want to view a ranked weekly member leaderboard and leave groups I no longer study with so that team progress is transparent and my memberships stay current.
* **Acceptance Criteria:**
  * **Given** I am a member of a group, **when** I view Study Groups, **then** a ranked leaderboard displays each member's eligible weekly completed sessions and minutes alongside progress toward the weekly group goal.
  * **Given** I confirm **Leave Group**, **when** processed, **then** I am removed from the roster and the group moves to Discover Groups.

---

## Epic 4: Smart Planning & Gamification

### SSPT-14 — Create and manage study tasks
* **Role:** Student | **Priority:** Medium | **Story Points:** 8 | **Release:** Stretch
* **Story:** As a student, I want to create study tasks with deadlines and priorities so that I can organize my study workload effectively.
* **Acceptance Criteria:**
  * **Given** a title, priority (`High`/`Medium`/`Low`), and valid deadline, **when** saved, **then** the task appears in my task list.
  * **Given** missing title or invalid deadline, **when** saved, **then** validation prevents creation.
  * **Given** an existing task, **when** I toggle completion or delete it, **then** the list updates immediately.

### SSPT-15 — Earn XP and achievement badges
* **Role:** Student | **Priority:** Low | **Story Points:** 8 | **Release:** Stretch
* **Story:** As a student, I want to earn XP and achievement badges for completing study activities so that I feel motivated to maintain my study habits.
* **Acceptance Criteria:**
  * **Given** eligible completed focus sessions or tasks, **when** evaluated, **then** XP is awarded idempotently (50 XP/session, 20 XP/task, 100 XP/unlocked badge).
  * **Given** a badge threshold is reached, **when** evaluated, **then** the badge unlocks on the Tasks & Badges tab.
  * **Given** an interrupted session or duplicate event, **when** evaluated, **then** 0 extra XP is granted.

### SSPT-16 — Receive study task reminders
* **Role:** Student | **Priority:** Medium | **Story Points:** 5 | **Release:** Stretch
* **Story:** As a student, I want to receive reminders about upcoming study tasks so that I don't miss important deadlines.
* **Acceptance Criteria:**
  * **Given** a pending task with reminders enabled and an upcoming deadline within its lead window, **when** evaluated, **then** one reminder displays in the top banner.
  * **Given** the task is completed, deleted, muted, or already dismissed, **when** evaluated, **then** no reminder is shown.

### SSPT-22 — Export and import study data backup (JSON) *(New)*
* **Role:** Student | **Priority:** Low | **Story Points:** 3 | **Release:** Stretch
* **Story:** As a student, I want to export and import my study data as a JSON file so that I can back up and restore my progress cleanly without a database server.
* **Acceptance Criteria:**
  * **Given** I click **Export JSON Backup**, **when** downloaded, **then** a complete valid JSON snapshot is saved locally.
  * **Given** I import a valid JSON backup, **when** validated, **then** the state is restored; malformed files are rejected with an error message.

---


### SSPT-23 — Register and sign in to a personal study account *(New)*
* **Role:** Student | **Priority:** High | **Story Points:** 5 | **Release:** MVP
* **Story:** As a student, I want to register and sign in with my own username and password so that my courses, sessions, streaks, and tasks remain private to my personal account.
* **Acceptance Criteria:**
  * **Given** valid registration details (full name, unique username, password ≥ 6 chars), **when** I click **Create Personal Account**, **then** my password is stored as a salted PBKDF2-HMAC-SHA256 hash and I am redirected to the Sign In screen with my username pre-filled.
  * **Given** valid credentials, **when** I sign in, **then** a Bearer session token is issued and stored in `localStorage` to load my personal dashboard.
  * **Given** no valid Bearer token is provided, **when** calling `/api/bootstrap` or any protected route, **then** HTTP 401 Unauthorized is returned.

### SSPT-24 — Toggle Light/Dark mode and interactive study theme *(New)*
* **Role:** Student | **Priority:** Low | **Story Points:** 3 | **Release:** Stretch
* **Story:** As a student, I want to switch between Light and Dark mode with a cohesive visual theme so that I can study comfortably during late-night sessions.
* **Acceptance Criteria:**
  * **Given** I click **Dark Mode** in the header or Sign In screen, **when** toggled, **then** the Indigo/Violet/Sky dark palette applies immediately across all panels and charts.
  * **Given** I refresh the browser, **when** the page reloads, **then** my chosen theme is restored automatically from `localStorage` (`fl_theme`).

---

## Traceability Matrix (User Stories ↔ Implementation ↔ Tests)

| Story ID | Implementation Location | Automated Test Coverage | Status |
|---|---|---|---|
| SSPT-5 | `src/server.py` (`create_course`), `src/static/js/app.js` | `test_02_courses_crud_validation_duplicate_and_archive` | PASS |
| SSPT-6 | `src/server.py` (`start_session`, `complete_session`), `rules.py` | `test_03_pomodoro_*`, `test_remaining_seconds_*`, `pomodoro_streak.feature` | PASS |
| SSPT-7 | `src/server.py` (`interrupt_session`), `rules.py` | `test_03_pomodoro_*`, `test_interrupted_*`, `pomodoro_streak.feature` | PASS |
| SSPT-8 | `src/server.py` (`add_distraction_note`), `index.html`, `app.js` | `test_03_pomodoro_start_notes_interrupt_complete_and_break` | PASS |
| SSPT-9 | `rules.py` (`compute_daily_focus_by_course`), `app.js` | `test_daily_focus_*`, `test_midnight_crossing_*`, `pomodoro_streak.feature` | PASS |
| SSPT-10 | `rules.py` (`compute_streak`), `app.js` | `test_streak_*`, `test_timezone_change_*`, `pomodoro_streak.feature` | PASS |
| SSPT-11 | `rules.py` (`compute_weekly_stats`), `app.js` (`renderWeeklyChart`) | `test_weekly_stats_and_empty_week` | PASS |
| SSPT-12 | `src/server.py` (`create_group`, `join_group`), `app.js` | `test_04_study_groups_join_private_duplicate_and_leave` | PASS |
| SSPT-13 | `rules.py` (`compute_group_challenge`), `app.js` | `test_group_challenge_*`, `study_groups.feature` (3 scenarios) | PASS |
| SSPT-14 | `src/server.py` (`create_task`, `update_task`, `delete_task`) | `test_05_tasks_reminders_profile_and_backup` | PASS |
| SSPT-15 | `rules.py` (`compute_gamification`), `app.js` | `test_gamification_*`, `planning_gamification.feature` | PASS |
| SSPT-16 | `rules.py` (`evaluate_due_reminders`), `server.py` (`dismiss_reminder`) | `test_task_reminders_*`, `planning_gamification.feature` | PASS |
| SSPT-17 | `src/server.py` (`update_profile`), `rules.py` (`is_valid_timezone`) | `test_timezone_validation`, `test_05_tasks_reminders_profile_and_backup` | PASS |
| SSPT-18 | `src/server.py` (`start_session` break), `rules.py` | `test_interrupted_and_break_sessions_*`, `test_03_pomodoro_*` | PASS |
| SSPT-19 | `src/server.py` (`update_course`, `delete_course`), `app.js` | `test_02_courses_crud_validation_duplicate_and_archive` | PASS |
| SSPT-20 | `src/server.py` (`leave_group`), `rules.py`, `app.js` | `test_04_study_groups_*`, `test_group_challenge_*` | PASS |
| SSPT-21 | `src/server.py` (`/api/sessions`), `app.js` (`renderHistoryTab`) | `test_03_pomodoro_*`, `test_01_health_and_frontend_assets` | PASS |
| SSPT-22 | `src/storage/json_store.py` (`export_data`, `import_data`), `server.py` | `test_05_tasks_reminders_profile_and_backup` | PASS |
| SSPT-23 | `src/storage/json_store.py` (PBKDF2), `src/server.py` (`/api/auth/*`), `app.js` | `test_auth_and_storage.py`, `test_01_health_assets_and_auth_lifecycle` | PASS |
| SSPT-24 | `src/templates/index.html`, `src/static/css/styles.css`, `src/static/js/app.js` | Manual responsive & theme-persistence QA + `test_01_health_assets_and_auth_lifecycle` | PASS |
