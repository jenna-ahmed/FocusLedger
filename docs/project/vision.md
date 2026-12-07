# Product Vision — FocusLedger (Study Streak & Pomodoro Tracker)

## One-Paragraph Product Vision

University students routinely plan to study every day but lose motivation after a few days when effort feels invisible or inconsistent. **FocusLedger** is a lightweight, distraction-free web application for **Students** and **Study-group members** that turns daily study intentions into verifiable habits. By pairing course-linked 25-minute Pomodoro sessions with strict interruption rules, local-timezone daily goal streaks, and collaborative weekly group challenges, FocusLedger rewards genuine uninterrupted focus and enables peers to stay accountable together.

## Target User Roles

1. **Student:** Manages courses, runs 25-minute focus sessions and 5-minute breaks, logs distractions, monitors daily per-course totals, configures daily goals and time zones, tracks streaks, plans tasks, and earns XP/badges.
2. **Study-group member:** Creates, joins, or leaves public/private study groups and contributes eligible completed focus sessions to shared weekly group challenges and leaderboards.

## Scope & Key Business Rule

* **Mandatory MVP Epics:**
  1. Course-linked 25-minute Pomodoro timer (with 5-minute break and interruption exclusion).
  2. Daily log of completed focus minutes per course.
  3. Configurable daily focus goal and streak counter with missed-day reset and IANA time-zone midnight handling.
  4. Study groups with weekly group challenges.
* **Key Rule (TDD & BDD Enforced):** A local calendar day counts toward the streak **only** if the student meets their daily focus goal; missing a full local day resets the current streak to zero; an interrupted or incomplete session contributes **zero** sessions and **zero** focus minutes everywhere.
* **Scope Note on `story-map.jpg`:** While an early draft story map placed weekly group challenges (`SSPT-13`) below the MVP line, the professor's project brief and `stories.md` explicitly mandate weekly group challenges as MVP. All 18 stories (both MVP and Stretch) are fully implemented in v1.0.
