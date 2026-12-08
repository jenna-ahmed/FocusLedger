# Sprint 3 User Validation & Backlog Adaptation (`feedback.md`)

During Sprint 3, the working MVP was tested with **3 university students** (synthetic feedback session) following the core user journey: create course → start/interrupt/complete Pomodoro → check daily total & streak → join study group challenge.

## Summarized User Feedback

1. **User 1 (CS Junior):** *"When I removed an old course from last semester, I worried my daily and weekly focus minutes for it would vanish."*
   * **Backlog Adaptation:** Added **`SSPT-19`** (archive courses that have recorded sessions instead of hard-deleting them, while still allowing permanent deletion of unused courses).
2. **User 2 (Engineering Sophomore):** *"After finishing a 25-minute block, I wanted an immediate prompt to start the 5-minute break without having to switch modes manually."*
   * **Backlog Adaptation:** Refined **`SSPT-18`** to display an inline post-focus break prompt (`Start 5m Break` / `Skip`) immediately upon completing a 25-minute focus session.
3. **User 3 (Data Science Senior):** *"In the Study Groups tab, seeing only the group total wasn't as motivating as seeing who contributed how many sessions this week, and I wanted a quick way to back up my local JSON data."*
   * **Backlog Adaptation:** Prioritized **`SSPT-20`** (ranked member challenge leaderboard + Leave Group) and **`SSPT-22`** (portable JSON export/import backup).
