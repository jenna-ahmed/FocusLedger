/* FocusLedger — Client Application (Vanilla JavaScript + Browser Local Storage)
 * Communicates with the Python REST API and maintains drift-free timer state
 * and UI preferences in Local Storage.
 */

(function () {
  "use strict";

  const STORAGE_KEYS = {
    USER: "fl_active_user",
    TAB: "fl_active_tab",
    COURSE: "fl_selected_course",
    SESSION_CACHE: "fl_active_session_cache",
    TOKEN: "fl_auth_token",
  };

  const RING_CIRCUMFERENCE = 2 * Math.PI * 98; // r=98 in SVG

  const state = {
    userId: localStorage.getItem(STORAGE_KEYS.USER) || "student-1",
    activeTab: localStorage.getItem(STORAGE_KEYS.TAB) || "focus",
    selectedDate: null,
    weekRef: null,
    timerMode: "focus", // "focus" | "break"
    taskFilter: "all",
    historyCourse: "",
    historyStatus: "",
    data: null,
    tickHandle: null,
    completingInFlight: false,
    authToken: localStorage.getItem("fl_auth_token") || "",
  };

  // --- Helpers ---
  function $(id) {
    return document.getElementById(id);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "info") {
    const container = $("toastContainer");
    const el = document.createElement("div");
    el.className = `toast ${type === "error" ? "toast-error" : type === "success" ? "toast-success" : ""}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3600);
  }

  function setAuthenticated(isAuth) {
    $("authOverlay").classList.toggle("hidden", isAuth);
    document.querySelector(".site-header").classList.toggle("hidden", !isAuth);
    document.querySelector("main.container").classList.toggle("hidden", !isAuth);
    if (!isAuth) {
      state.authToken = "";
      localStorage.removeItem(STORAGE_KEYS.TOKEN);
      if (state.tickHandle) {
        clearInterval(state.tickHandle);
        state.tickHandle = null;
      }
    }
  }

  async function apiFetch(url, options = {}) {
    const authHeader = state.authToken ? { Authorization: `Bearer ${state.authToken}` } : {};
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...authHeader, ...(options.headers || {}) },
      ...options,
    });
    const body = await res.json().catch(() => ({}));
    if (res.status === 401 && !url.startsWith("/api/auth/")) {
      setAuthenticated(false);
    }
    if (!res.ok) {
      const err = new Error(body.error || "Request failed.");
      err.status = res.status;
      err.body = body;
      throw err;
    }
    return body;
  }

  function formatMMSS(totalSeconds) {
    const clamped = Math.max(0, Math.floor(totalSeconds));
    const mins = Math.floor(clamped / 60);
    const secs = clamped % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function formatTimeShort(isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function formatDateTimeShort(isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function shiftDateIso(dateIso, deltaDays) {
    const parts = dateIso.split("-").map(Number);
    const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2] + deltaDays));
    return d.toISOString().slice(0, 10);
  }

  // --- Bootstrap & State Sync ---
  async function loadBootstrap() {
    const params = new URLSearchParams({ user_id: state.userId });
    if (state.selectedDate) params.set("date", state.selectedDate);
    if (state.weekRef) params.set("week_ref", state.weekRef);

    const data = await apiFetch(`/api/bootstrap?${params.toString()}`);
    state.data = data;
    state.userId = data.user.id;
    state.selectedDate = data.daily_focus.date;
    state.weekRef = data.weekly_stats.week_start;

    localStorage.setItem(STORAGE_KEYS.USER, state.userId);
    if (data.active_session) {
      localStorage.setItem(
        STORAGE_KEYS.SESSION_CACHE,
        JSON.stringify({
          id: data.active_session.id,
          started_at: data.active_session.started_at,
          duration_minutes: data.active_session.duration_minutes,
          type: data.active_session.type,
        })
      );
      state.timerMode = data.active_session.type;
    } else {
      localStorage.removeItem(STORAGE_KEYS.SESSION_CACHE);
    }

    renderAll();
    syncTimerLoop();
  }

  function renderAll() {
    if (!state.data) return;
    renderHeader();
    renderReminders();
    renderTimer();
    renderCourses();
    renderQuickStreak();
    renderProgressTab();
    renderGroupsTab();
    renderTasksAndBadgesTab();
    renderHistoryTab();
  }

  // --- Header & Navigation ---
  function renderHeader() {
    $("activeUserLabel").textContent = state.data.user.display_name;

    document.querySelectorAll(".nav-tab").forEach((btn) => {
      const active = btn.dataset.tab === state.activeTab;
      btn.classList.toggle("active", active);
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === `tab-${state.activeTab}`);
    });
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    localStorage.setItem(STORAGE_KEYS.TAB, tabName);
    renderHeader();
  }

  // --- Due Task Reminders (SSPT-16) ---
  function renderReminders() {
    const banner = $("reminderBanner");
    const reminders = state.data.due_reminders || [];
    if (!reminders.length) {
      banner.classList.add("hidden");
      banner.innerHTML = "";
      return;
    }

    banner.classList.remove("hidden");
    banner.innerHTML = `
      <div class="reminder-inner">
        ${reminders
          .map((r) => {
            const timing = r.overdue
              ? "Overdue"
              : r.minutes_until <= 60
              ? `Due in ${Math.max(1, r.minutes_until)} min`
              : `Due ${formatDateTimeShort(r.deadline)}`;
            return `
              <div class="reminder-item">
                <span><strong>Task Reminder (${escapeHtml(r.priority)}):</strong> ${escapeHtml(
                  r.title
                )} &mdash; <em>${escapeHtml(timing)}</em></span>
                <button class="btn btn-outline btn-sm dismiss-reminder-btn" data-key="${escapeHtml(
                  r.dedup_key
                )}" type="button">Dismiss</button>
              </div>
            `;
          })
          .join("")}
      </div>
    `;
  }

  // --- Pomodoro Timer (SSPT-6, SSPT-7, SSPT-8, SSPT-18) ---
  function getActiveRemainingSeconds() {
    const active = state.data && state.data.active_session;
    if (!active) return state.timerMode === "focus" ? 25 * 60 : 5 * 60;
    const startedMs = new Date(active.started_at).getTime();
    const totalSec = active.duration_minutes * 60;
    const elapsedSec = Math.max(0, Math.floor((Date.now() - startedMs) / 1000));
    return Math.max(0, totalSec - elapsedSec);
  }

  function renderTimer() {
    const active = state.data.active_session;
    const activeCourses = state.data.courses.filter((c) => !c.archived);
    const select = $("timerCourseSelect");

    const savedCourse = localStorage.getItem(STORAGE_KEYS.COURSE) || "";
    const currentChoice = active ? active.course_id : select.value || savedCourse;

    select.innerHTML =
      `<option value="">— Select an active course —</option>` +
      activeCourses
        .map(
          (c) =>
            `<option value="${escapeHtml(c.id)}" ${c.id === currentChoice ? "selected" : ""}>${escapeHtml(
              c.code
            )} — ${escapeHtml(c.name)}</option>`
        )
        .join("");

    const isRunning = Boolean(active);
    const mode = isRunning ? active.type : state.timerMode;
    $("modeFocusBtn").classList.toggle("active", mode === "focus");
    $("modeBreakBtn").classList.toggle("active", mode === "break");
    $("modeFocusBtn").disabled = isRunning;
    $("modeBreakBtn").disabled = isRunning;
    $("courseSelectRow").classList.toggle("hidden", mode === "break");
    select.disabled = isRunning;

    $("startSessionBtn").classList.toggle("hidden", isRunning);
    $("startSessionBtn").textContent = mode === "focus" ? "Start 25m Focus Session" : "Start 5m Break";
    $("interruptSessionBtn").classList.toggle("hidden", !isRunning);
    $("demoCompleteBtn").classList.toggle("hidden", !isRunning);

    const badge = $("timerStatusBadge");
    const ring = $("timerRingProgress");
    ring.classList.toggle("mode-break", mode === "break");

    if (isRunning) {
      badge.textContent = mode === "focus" ? "Focusing" : "On Break";
      badge.className = `status-pill ${mode === "focus" ? "status-running" : "status-break"}`;
      $("timerMeta").textContent =
        mode === "focus" ? `${active.course_code} · ${active.course_name}` : "5-minute restorative break";
      $("distractionBox").classList.toggle("hidden", mode !== "focus");
      renderActiveNotes(active.distraction_notes || []);
    } else {
      badge.textContent = "Ready";
      badge.className = "status-pill status-idle";
      $("timerMeta").textContent =
        mode === "focus" ? "Select a course to start a 25-minute block" : "Optional 5-minute Pomodoro break";
      $("distractionBox").classList.add("hidden");
    }

    updateTimerDisplay();
  }

  function updateTimerDisplay() {
    const active = state.data && state.data.active_session;
    const totalSec = active
      ? active.duration_minutes * 60
      : state.timerMode === "focus"
      ? 25 * 60
      : 5 * 60;
    const remSec = getActiveRemainingSeconds();

    $("timerDisplay").textContent = formatMMSS(remSec);
    const fraction = totalSec > 0 ? remSec / totalSec : 1;
    const offset = RING_CIRCUMFERENCE * (1 - fraction);
    $("timerRingProgress").style.strokeDasharray = String(RING_CIRCUMFERENCE);
    $("timerRingProgress").style.strokeDashoffset = String(offset);

    if (active && remSec <= 0 && !state.completingInFlight) {
      completeActiveSession(false);
    }
  }

  function syncTimerLoop() {
    if (state.tickHandle) {
      clearInterval(state.tickHandle);
      state.tickHandle = null;
    }
    if (state.data && state.data.active_session) {
      state.tickHandle = setInterval(updateTimerDisplay, 500);
    }
  }

  function renderActiveNotes(notes) {
    const list = $("activeNotesList");
    if (!notes.length) {
      list.innerHTML = `<li class="muted">No distractions logged during this session.</li>`;
      return;
    }
    list.innerHTML = notes
      .map(
        (n) => `
          <li>
            <span>${escapeHtml(n.text)}</span>
            <span class="note-time">${escapeHtml(formatTimeShort(n.created_at))}</span>
          </li>
        `
      )
      .join("");
  }

  async function completeActiveSession(demoFastForward) {
    const active = state.data && state.data.active_session;
    if (!active || state.completingInFlight) return;
    state.completingInFlight = true;
    const wasFocus = active.type === "focus";
    try {
      const res = await apiFetch(`/api/sessions/${active.id}/complete`, {
        method: "POST",
        body: JSON.stringify({ demo_fast_forward: demoFastForward }),
      });
      showToast(res.message, "success");
      await loadBootstrap();
      if (wasFocus) {
        $("breakPrompt").classList.remove("hidden");
      }
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      state.completingInFlight = false;
    }
  }

  // --- Quick Streak & Courses Panel (SSPT-5, SSPT-19) ---
  function renderQuickStreak() {
    const streak = state.data.streak;
    $("quickTzTag").textContent = streak.timezone;
    $("quickStreakCount").textContent = String(streak.current_streak);
    $("quickGoalRatio").textContent = `${streak.today_sessions} / ${streak.daily_goal_sessions} sessions`;
    const pct = Math.min(100, Math.round((streak.today_sessions / streak.daily_goal_sessions) * 100));
    $("quickGoalBar").style.width = `${pct}%`;

    if (streak.today_goal_met) {
      $("quickGoalHint").textContent = "Daily goal achieved! Today counts toward your streak.";
    } else {
      const rem = streak.remaining_sessions_today;
      $("quickGoalHint").textContent = `Complete ${rem} more uninterrupted 25m ${
        rem === 1 ? "session" : "sessions"
      } today to meet your goal.`;
    }
  }

  function renderCourses() {
    const courses = state.data.courses || [];
    const activeCount = courses.filter((c) => !c.archived).length;
    $("courseCountTag").textContent = `${activeCount} active`;

    const list = $("courseList");
    if (!courses.length) {
      list.innerHTML = `<li class="empty-state"><strong>No courses yet</strong>Add your first course above to start a linked Pomodoro session.</li>`;
      return;
    }

    list.innerHTML = courses
      .map(
        (c) => `
          <li class="course-item ${c.archived ? "archived" : ""}">
            <div class="course-info">
              <span class="color-dot" style="background:${escapeHtml(c.color)}"></span>
              <div>
                <div class="course-title">${escapeHtml(c.name)} ${
                  c.archived ? '<span class="tag">Archived</span>' : ""
                }</div>
                <div class="course-code-badge">${escapeHtml(c.code)}</div>
              </div>
            </div>
            <div class="course-actions">
              <button class="btn btn-ghost btn-sm edit-course-btn" data-id="${escapeHtml(c.id)}" type="button">Edit</button>
              ${
                c.archived
                  ? `<button class="btn btn-ghost btn-sm restore-course-btn" data-id="${escapeHtml(c.id)}" type="button">Restore</button>`
                  : `<button class="btn btn-ghost btn-sm delete-course-btn" data-id="${escapeHtml(c.id)}" type="button">Remove</button>`
              }
            </div>
          </li>
        `
      )
      .join("");
  }

  // --- Progress & Streak Tab (SSPT-9, SSPT-10, SSPT-11, SSPT-17) ---
  function renderProgressTab() {
    const { streak, daily_focus: daily, weekly_stats: weekly, user, timezones } = state.data;

    $("kpiCurrentStreak").textContent = `${streak.current_streak} ${streak.current_streak === 1 ? "day" : "days"}`;
    $("kpiStreakSub").textContent = streak.today_goal_met
      ? "Today's goal completed"
      : `${streak.remaining_sessions_today} session(s) left today`;
    $("kpiLongestStreak").textContent = `${streak.longest_streak} ${streak.longest_streak === 1 ? "day" : "days"}`;
    $("kpiQualifyingDays").textContent = `${streak.total_qualifying_days} qualifying days total`;
    $("kpiDailyMinutes").textContent = `${daily.total_minutes} min`;
    $("kpiDailySessions").textContent = `${daily.total_sessions} completed session(s) on ${daily.date}`;
    $("kpiWeeklyMinutes").textContent = `${weekly.total_minutes} min`;
    $("kpiWeeklySessions").textContent = `${weekly.total_sessions} completed session(s) this week`;

    $("dailyDatePicker").value = daily.date;

    // Daily Focus Breakdown
    const bd = $("dailyCourseBreakdown");
    if (daily.is_empty) {
      bd.innerHTML = `
        <div class="empty-state">
          <strong>No completed focus time recorded for ${escapeHtml(daily.date)}</strong>
          Complete an uninterrupted 25-minute Pomodoro session to see per-course focus minutes here.
        </div>
      `;
    } else {
      bd.innerHTML = `<div class="breakdown-list">${daily.by_course
        .map((item) => {
          const share = Math.round((item.minutes / daily.total_minutes) * 100);
          return `
            <div class="breakdown-row">
              <div class="breakdown-head">
                <span><strong>${escapeHtml(item.course_code)}</strong> &middot; ${escapeHtml(item.course_name)}</span>
                <strong>${item.minutes} min (${item.sessions})</strong>
              </div>
              <div class="progress-bar">
                <div class="progress-fill" style="width:${share}%; background:${escapeHtml(item.color)}"></div>
              </div>
            </div>
          `;
        })
        .join("")}</div>`;
    }

    // Settings Form
    $("dailyGoalInput").value = user.daily_goal_sessions;
    $("remindersToggle").checked = Boolean(user.reminders_enabled);
    const tzSelect = $("timezoneSelect");
    const tzOptions = timezones.includes(user.timezone) ? timezones : [user.timezone, ...timezones];
    tzSelect.innerHTML = tzOptions
      .map((tz) => `<option value="${escapeHtml(tz)}" ${tz === user.timezone ? "selected" : ""}>${escapeHtml(tz)}</option>`)
      .join("");

    // 14-day Streak Consistency Calendar
    $("streakCalendar").innerHTML = streak.recent_days
      .map(
        (d) => `
          <div class="cal-day ${d.goal_met ? "met" : ""} ${d.is_today ? "today" : ""}" title="${escapeHtml(
            `${d.date}: ${d.sessions} sessions (${d.minutes} min)`
          )}">
            <span class="cal-wd">${escapeHtml(d.weekday)}</span>
            <span class="cal-cnt">${d.sessions}</span>
          </div>
        `
      )
      .join("");

    // Weekly Statistics SVG Chart (SSPT-11)
    $("weekRangeLabel").textContent = `${weekly.week_start} to ${weekly.week_end} (${weekly.timezone})`;
    renderWeeklyChart(weekly);
  }

  function renderWeeklyChart(weekly) {
    const container = $("weeklyChartContainer");
    if (weekly.is_empty) {
      container.innerHTML = `
        <div class="empty-state">
          <strong>No eligible completed sessions in this week</strong>
          Completed 25-minute focus sessions between ${escapeHtml(weekly.week_start)} and ${escapeHtml(
            weekly.week_end
          )} will appear here.
        </div>
      `;
      return;
    }

    const maxMin = Math.max(50, ...weekly.days.map((d) => d.minutes));
    const width = 700;
    const height = 210;
    const padTop = 24;
    const padBottom = 42;
    const chartH = height - padTop - padBottom;
    const barW = 54;
    const step = width / 7;

    const bars = weekly.days
      .map((d, idx) => {
        const barH = Math.round((d.minutes / maxMin) * chartH);
        const x = Math.round(idx * step + (step - barW) / 2);
        const y = padTop + (chartH - barH);
        return `
          <g>
            <rect x="${x}" y="${y}" width="${barW}" height="${Math.max(barH, 2)}" rx="5" fill="${
              d.minutes > 0 ? "#4F46E5" : "#E4E1D8"
            }"></rect>
            <text x="${x + barW / 2}" y="${y - 6}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#1A1B1E">${
              d.minutes > 0 ? `${d.minutes}m` : "0"
            }</text>
            <text x="${x + barW / 2}" y="${height - 20}" text-anchor="middle" font-size="12" font-weight="600" fill="#1A1B1E">${escapeHtml(
              d.label
            )}</text>
            <text x="${x + barW / 2}" y="${height - 5}" text-anchor="middle" font-size="10.5" fill="#767B87">${escapeHtml(
              d.day_num
            )}</text>
          </g>
        `;
      })
      .join("");

    container.innerHTML = `
      <svg class="weekly-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Weekly focus minutes bar chart">
        <line x1="16" y1="${padTop + chartH}" x2="${width - 16}" y2="${padTop + chartH}" stroke="#E4E1D8" stroke-width="1"></line>
        ${bars}
      </svg>
    `;
  }

  // --- Study Groups & Weekly Challenges (SSPT-12, SSPT-13, SSPT-20) ---
  function renderGroupsTab() {
    const groups = state.data.groups || [];
    const myGroups = groups.filter((g) => g.is_member);
    const otherGroups = groups.filter((g) => !g.is_member);

    const myEl = $("myGroupsList");
    if (!myGroups.length) {
      myEl.innerHTML = `<div class="empty-state"><strong>You haven't joined a study group yet</strong>Join an open group below or create one on the right to start a weekly challenge.</div>`;
    } else {
      myEl.innerHTML = myGroups
        .map((g) => {
          const ch = g.challenge;
          return `
            <article class="group-card">
              <div class="group-head">
                <div>
                  <h3>${escapeHtml(g.name)}</h3>
                  <p class="muted">${escapeHtml(g.description)}</p>
                  <div class="group-badges">
                    <span class="tag">${g.member_count}/${g.max_members} members</span>
                    <span class="tag">${g.is_private ? "Private" : "Public"}</span>
                    ${g.invite_code ? `<span class="tag">Invite Code: ${escapeHtml(g.invite_code)}</span>` : ""}
                    <span class="tag">Week: ${escapeHtml(ch.week_start)} &ndash; ${escapeHtml(ch.week_end)}</span>
                  </div>
                </div>
                <button class="btn btn-outline btn-sm leave-group-btn" data-id="${escapeHtml(g.id)}" type="button">Leave Group</button>
              </div>

              <div class="goal-line">
                <span>Weekly Group Challenge Progress</span>
                <strong>${ch.total_minutes} / ${ch.weekly_goal_minutes} min (${ch.progress_percent}%)</strong>
              </div>
              <div class="progress-bar">
                <div class="progress-fill" style="width:${ch.progress_percent}%"></div>
              </div>

              <table class="leaderboard-table">
                <thead>
                  <tr>
                    <th>Member</th>
                    <th class="num">Completed Sessions</th>
                    <th class="num">Focus Minutes</th>
                  </tr>
                </thead>
                <tbody>
                  ${ch.leaderboard
                    .map(
                      (m) => `
                        <tr>
                          <td>${escapeHtml(m.display_name)} ${
                            m.user_id === state.userId ? '<span class="tag">You</span>' : ""
                          }</td>
                          <td class="num">${m.sessions}</td>
                          <td class="num"><strong>${m.minutes} min</strong></td>
                        </tr>
                      `
                    )
                    .join("")}
                </tbody>
              </table>
            </article>
          `;
        })
        .join("");
    }

    const discEl = $("discoverGroupsList");
    if (!otherGroups.length) {
      discEl.innerHTML = `<div class="empty-state"><strong>All available groups joined</strong>You are already a member of every listed study group.</div>`;
    } else {
      discEl.innerHTML = otherGroups
        .map(
          (g) => `
            <article class="group-card">
              <div class="group-head">
                <div>
                  <h3>${escapeHtml(g.name)}</h3>
                  <p class="muted">${escapeHtml(g.description)}</p>
                  <div class="group-badges">
                    <span class="tag">${g.member_count}/${g.max_members} members</span>
                    <span class="tag">${g.is_private ? "Private (Invite Code)" : "Public"}</span>
                    <span class="tag">Weekly Goal: ${g.weekly_goal_minutes} min</span>
                  </div>
                </div>
              </div>
              <div class="join-row">
                ${
                  g.is_full
                    ? `<span class="tag">Group Full</span>`
                    : `
                      ${
                        g.is_private
                          ? `<input type="text" class="input-field input-sm join-code-input" data-id="${escapeHtml(
                              g.id
                            )}" placeholder="Enter invite code" style="max-width:190px">`
                          : ""
                      }
                      <button class="btn btn-primary btn-sm join-group-btn" data-id="${escapeHtml(
                        g.id
                      )}" type="button">Join Group</button>
                    `
                }
              </div>
            </article>
          `
        )
        .join("");
    }
  }

  // --- Tasks & Gamification Tab (SSPT-14, SSPT-15, SSPT-16) ---
  function renderTasksAndBadgesTab() {
    const { courses, tasks, gamification: gam } = state.data;
    const courseSelect = $("taskCourseSelect");
    const activeCourses = courses.filter((c) => !c.archived);
    const courseMap = Object.fromEntries(courses.map((c) => [c.id, c]));

    courseSelect.innerHTML =
      `<option value="">General</option>` +
      activeCourses
        .map((c) => `<option value="${escapeHtml(c.id)}">${escapeHtml(c.code)}</option>`)
        .join("");

    document.querySelectorAll("[data-task-filter]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.taskFilter === state.taskFilter);
    });

    const filtered = tasks.filter((t) => {
      if (state.taskFilter === "pending") return t.status !== "completed";
      if (state.taskFilter === "completed") return t.status === "completed";
      return true;
    });

    const listEl = $("taskList");
    if (!filtered.length) {
      listEl.innerHTML = `<li class="empty-state"><strong>No study tasks in this view</strong>Add a study task with a deadline above to organize your workload.</li>`;
    } else {
      listEl.innerHTML = filtered
        .map((t) => {
          const crs = courseMap[t.course_id];
          const isDone = t.status === "completed";
          return `
            <li class="task-item ${isDone ? "done" : ""}">
              <div class="task-left">
                <input type="checkbox" class="toggle-task-cb" data-id="${escapeHtml(t.id)}" ${
                  isDone ? "checked" : ""
                } aria-label="Mark task complete">
                <div>
                  <span class="task-title">${escapeHtml(t.title)}</span>
                  <div class="task-meta">
                    <span class="tag prio-${escapeHtml(t.priority)}">${escapeHtml(t.priority)}</span>
                    ${crs ? `<span class="tag">${escapeHtml(crs.code)}</span>` : ""}
                    <span>Due ${escapeHtml(formatDateTimeShort(t.deadline))}</span>
                    ${t.reminder_enabled && !isDone ? `<span>&middot; Reminder on</span>` : ""}
                  </div>
                </div>
              </div>
              <button class="btn btn-ghost btn-sm delete-task-btn" data-id="${escapeHtml(t.id)}" type="button">Delete</button>
            </li>
          `;
        })
        .join("");
    }

    // Gamification
    $("levelBadge").textContent = `Level ${gam.level}`;
    $("xpTotalLabel").textContent = `${gam.total_xp} XP`;
    $("xpNextLabel").textContent = `${gam.xp_to_next_level} XP to Level ${gam.level + 1}`;
    const xpPct = Math.round((gam.xp_in_level / gam.xp_per_level) * 100);
    $("xpProgressBar").style.width = `${xpPct}%`;

    $("badgesGrid").innerHTML = gam.badges
      .map(
        (b) => `
          <div class="badge-card ${b.unlocked ? "unlocked" : ""}">
            <div class="badge-title">
              <span>${escapeHtml(b.title)}</span>
              <span class="tag">${b.unlocked ? "Unlocked" : "Locked"}</span>
            </div>
            <p class="badge-desc">${escapeHtml(b.description)}</p>
            <span class="badge-prog">${escapeHtml(b.progress)}</span>
          </div>
        `
      )
      .join("");
  }

  // --- Session History & Backup Tab (SSPT-21, SSPT-22) ---
  function renderHistoryTab() {
    const { courses, session_history: history } = state.data;
    const courseFilter = $("historyCourseFilter");
    courseFilter.innerHTML =
      `<option value="">All courses</option>` +
      courses
        .map(
          (c) =>
            `<option value="${escapeHtml(c.id)}" ${c.id === state.historyCourse ? "selected" : ""}>${escapeHtml(
              c.code
            )} — ${escapeHtml(c.name)}</option>`
        )
        .join("");
    $("historyStatusFilter").value = state.historyStatus;

    const filtered = history.filter((s) => {
      if (state.historyCourse && s.course_id !== state.historyCourse) return false;
      if (state.historyStatus && s.status !== state.historyStatus) return false;
      return true;
    });

    const container = $("sessionHistoryList");
    if (!filtered.length) {
      container.innerHTML = `<div class="empty-state"><strong>No sessions match your filters</strong>Start and finish a Pomodoro focus session to build your study ledger.</div>`;
      return;
    }

    container.innerHTML = `<div class="history-list">${filtered
      .map((s) => {
        const credited = s.type === "focus" && s.status === "Completed" ? "25 min credited" : "0 min credited";
        const notes = s.distraction_notes || [];
        const notesHtml = notes.length
          ? `<ul class="notes-list">${notes
              .map(
                (n) =>
                  `<li><span>${escapeHtml(n.text)}</span><span class="note-time">${escapeHtml(
                    formatTimeShort(n.created_at)
                  )}</span></li>`
              )
              .join("")}</ul>`
          : "";
        return `
          <div class="history-item">
            <div class="history-top">
              <div>
                <strong>${escapeHtml(s.course_code)}</strong> &middot; ${escapeHtml(s.course_name)}
                <div class="muted small-text">Credited date: ${escapeHtml(s.credited_date)} (${escapeHtml(
                  s.credited_timezone
                )}) &middot; Started ${escapeHtml(formatDateTimeShort(s.started_at))}</div>
              </div>
              <div class="group-badges">
                <span class="status-pill status-${escapeHtml(s.status.toLowerCase())}">${escapeHtml(s.status)}</span>
                <span class="tag">${credited}</span>
              </div>
            </div>
            ${notesHtml}
          </div>
        `;
      })
      .join("")}</div>`;
  }

  // --- Event Binding ---
  function bindEvents() {
    // Tabs
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Authentication UI
    $("showLoginTab").addEventListener("click", () => {
      $("showLoginTab").classList.add("active");
      $("showRegisterTab").classList.remove("active");
      $("loginForm").classList.remove("hidden");
      $("registerForm").classList.add("hidden");
      $("authError").classList.add("hidden");
    });
    $("showRegisterTab").addEventListener("click", () => {
      $("showRegisterTab").classList.add("active");
      $("showLoginTab").classList.remove("active");
      $("registerForm").classList.remove("hidden");
      $("loginForm").classList.add("hidden");
      $("authError").classList.add("hidden");
    });
    $("loginForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("authError").classList.add("hidden");
      try {
        const res = await apiFetch("/api/auth/login", {
          method: "POST",
          body: JSON.stringify({
            username: $("loginUsername").value,
            password: $("loginPassword").value,
          }),
        });
        state.authToken = res.token;
        localStorage.setItem(STORAGE_KEYS.TOKEN, res.token);
        $("loginForm").reset();
        setAuthenticated(true);
        await loadBootstrap();
        showToast(res.message, "success");
      } catch (err) {
        $("authError").textContent = err.message;
        $("authError").classList.remove("hidden");
      }
    });
    $("registerForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("authError").classList.add("hidden");
      try {
        const res = await apiFetch("/api/auth/register", {
          method: "POST",
          body: JSON.stringify({
            display_name: $("regDisplayName").value,
            username: $("regUsername").value,
            password: $("regPassword").value,
            timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "Africa/Cairo",
          }),
        });
        const createdUsername = $("regUsername").value.trim();
        $("registerForm").reset();
        $("showLoginTab").click();
        $("loginUsername").value = createdUsername;
        $("loginPassword").focus();
        showToast("Account created! Please sign in with your new credentials.", "success");
      } catch (err) {
        $("authError").textContent = err.message;
        $("authError").classList.remove("hidden");
      }
    });
    $("logoutBtn").addEventListener("click", async () => {
      try {
        await apiFetch("/api/auth/logout", { method: "POST" });
      } catch (_) {}
      setAuthenticated(false);
      showToast("Signed out.");
    });

    // Timer mode switch
    $("modeFocusBtn").addEventListener("click", () => {
      state.timerMode = "focus";
      renderTimer();
    });
    $("modeBreakBtn").addEventListener("click", () => {
      state.timerMode = "break";
      renderTimer();
    });

    $("timerCourseSelect").addEventListener("change", (e) => {
      localStorage.setItem(STORAGE_KEYS.COURSE, e.target.value);
      $("timerCourseError").classList.add("hidden");
    });

    // Start session
    $("startSessionBtn").addEventListener("click", async () => {
      const courseId = $("timerCourseSelect").value;
      if (state.timerMode === "focus" && !courseId) {
        $("timerCourseError").textContent = "Please select a course before starting a Pomodoro focus session.";
        $("timerCourseError").classList.remove("hidden");
        return;
      }
      $("timerCourseError").classList.add("hidden");
      $("breakPrompt").classList.add("hidden");
      try {
        const res = await apiFetch("/api/sessions/start", {
          method: "POST",
          body: JSON.stringify({
            user_id: state.userId,
            type: state.timerMode,
            course_id: state.timerMode === "focus" ? courseId : null,
          }),
        });
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // Interrupt session
    $("interruptSessionBtn").addEventListener("click", async () => {
      const active = state.data && state.data.active_session;
      if (!active) return;
      const confirmed = window.confirm(
        "Interrupt this active session? Incomplete sessions earn 0 focus minutes and do not count toward your daily goal or streak."
      );
      if (!confirmed) return;
      try {
        const res = await apiFetch(`/api/sessions/${active.id}/interrupt`, { method: "POST" });
        showToast(res.message);
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // Demo fast-forward completion
    $("demoCompleteBtn").addEventListener("click", () => completeActiveSession(true));

    // Break prompt buttons
    $("startBreakQuickBtn").addEventListener("click", async () => {
      $("breakPrompt").classList.add("hidden");
      state.timerMode = "break";
      try {
        const res = await apiFetch("/api/sessions/start", {
          method: "POST",
          body: JSON.stringify({ user_id: state.userId, type: "break" }),
        });
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
    $("dismissBreakBtn").addEventListener("click", () => $("breakPrompt").classList.add("hidden"));

    // Distraction note form
    $("distractionForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const active = state.data && state.data.active_session;
      if (!active) return;
      const text = $("distractionInput").value.trim();
      if (!text) {
        $("distractionError").textContent = "Please enter a short distraction note before saving.";
        $("distractionError").classList.remove("hidden");
        return;
      }
      $("distractionError").classList.add("hidden");
      try {
        await apiFetch(`/api/sessions/${active.id}/notes`, {
          method: "POST",
          body: JSON.stringify({ text }),
        });
        $("distractionInput").value = "";
        showToast("Distraction note recorded.", "success");
        await loadBootstrap();
      } catch (err) {
        $("distractionError").textContent = err.message;
        $("distractionError").classList.remove("hidden");
      }
    });

    // Add Course form
    $("addCourseForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("courseCodeErr").classList.add("hidden");
      $("courseNameErr").classList.add("hidden");
      try {
        const res = await apiFetch("/api/courses", {
          method: "POST",
          body: JSON.stringify({
            user_id: state.userId,
            code: $("courseCodeInput").value,
            name: $("courseNameInput").value,
            color: $("courseColorInput").value,
          }),
        });
        $("courseCodeInput").value = "";
        $("courseNameInput").value = "";
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        const fields = (err.body && err.body.fields) || {};
        if (fields.code) {
          $("courseCodeErr").textContent = fields.code;
          $("courseCodeErr").classList.remove("hidden");
        }
        if (fields.name) {
          $("courseNameErr").textContent = fields.name;
          $("courseNameErr").classList.remove("hidden");
        }
        showToast(err.message, "error");
      }
    });

    // Course list actions (edit / remove / restore)
    $("courseList").addEventListener("click", async (e) => {
      const editBtn = e.target.closest(".edit-course-btn");
      if (editBtn) {
        const course = state.data.courses.find((c) => c.id === editBtn.dataset.id);
        if (!course) return;
        $("editCourseId").value = course.id;
        $("editCourseCode").value = course.code;
        $("editCourseName").value = course.name;
        $("editCourseColor").value = course.color;
        $("editCourseModal").classList.remove("hidden");
        return;
      }

      const delBtn = e.target.closest(".delete-course-btn");
      if (delBtn) {
        try {
          const res = await apiFetch(`/api/courses/${delBtn.dataset.id}`, { method: "DELETE" });
          showToast(res.message);
          await loadBootstrap();
        } catch (err) {
          showToast(err.message, "error");
        }
        return;
      }

      const resBtn = e.target.closest(".restore-course-btn");
      if (resBtn) {
        try {
          await apiFetch(`/api/courses/${resBtn.dataset.id}`, {
            method: "PATCH",
            body: JSON.stringify({ archived: false }),
          });
          showToast("Course restored.", "success");
          await loadBootstrap();
        } catch (err) {
          showToast(err.message, "error");
        }
      }
    });

    // Edit course modal
    const closeEditModal = () => $("editCourseModal").classList.add("hidden");
    $("closeEditModalBtn").addEventListener("click", closeEditModal);
    $("cancelEditModalBtn").addEventListener("click", closeEditModal);
    $("editCourseForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const id = $("editCourseId").value;
      try {
        const res = await apiFetch(`/api/courses/${id}`, {
          method: "PATCH",
          body: JSON.stringify({
            code: $("editCourseCode").value,
            name: $("editCourseName").value,
            color: $("editCourseColor").value,
          }),
        });
        closeEditModal();
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // Daily date picker & Week navigation
    $("dailyDatePicker").addEventListener("change", async (e) => {
      if (!e.target.value) return;
      state.selectedDate = e.target.value;
      await loadBootstrap();
    });

    $("prevWeekBtn").addEventListener("click", async () => {
      state.weekRef = shiftDateIso(state.weekRef, -7);
      await loadBootstrap();
    });
    $("nextWeekBtn").addEventListener("click", async () => {
      state.weekRef = shiftDateIso(state.weekRef, 7);
      await loadBootstrap();
    });
    $("thisWeekBtn").addEventListener("click", async () => {
      state.weekRef = null;
      await loadBootstrap();
    });

    // Settings form (Daily goal & Timezone)
    $("settingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await apiFetch("/api/profile", {
          method: "PATCH",
          body: JSON.stringify({
            user_id: state.userId,
            daily_goal_sessions: Number($("dailyGoalInput").value),
            timezone: $("timezoneSelect").value,
            reminders_enabled: $("remindersToggle").checked,
          }),
        });
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // Study Groups
    $("groupPrivateInput").addEventListener("change", (e) => {
      $("groupCodeWrap").classList.toggle("hidden", !e.target.checked);
    });

    $("createGroupForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await apiFetch("/api/groups", {
          method: "POST",
          body: JSON.stringify({
            user_id: state.userId,
            name: $("groupNameInput").value,
            description: $("groupDescInput").value,
            weekly_goal_minutes: Number($("groupGoalInput").value),
            max_members: Number($("groupMaxInput").value),
            is_private: $("groupPrivateInput").checked,
            invite_code: $("groupCodeInput").value,
          }),
        });
        $("createGroupForm").reset();
        $("groupCodeWrap").classList.add("hidden");
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    $("tab-groups").addEventListener("click", async (e) => {
      const joinBtn = e.target.closest(".join-group-btn");
      if (joinBtn) {
        const gid = joinBtn.dataset.id;
        const codeInput = document.querySelector(`.join-code-input[data-id="${gid}"]`);
        const inviteCode = codeInput ? codeInput.value : "";
        try {
          const res = await apiFetch(`/api/groups/${gid}/join`, {
            method: "POST",
            body: JSON.stringify({ user_id: state.userId, invite_code: inviteCode }),
          });
          showToast(res.message, "success");
          await loadBootstrap();
        } catch (err) {
          showToast(err.message, "error");
        }
        return;
      }

      const leaveBtn = e.target.closest(".leave-group-btn");
      if (leaveBtn) {
        if (!window.confirm("Leave this study group?")) return;
        try {
          const res = await apiFetch(`/api/groups/${leaveBtn.dataset.id}/leave`, {
            method: "POST",
            body: JSON.stringify({ user_id: state.userId }),
          });
          showToast(res.message);
          await loadBootstrap();
        } catch (err) {
          showToast(err.message, "error");
        }
      }
    });

    // Tasks
    document.querySelectorAll("[data-task-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.taskFilter = btn.dataset.taskFilter;
        renderTasksAndBadgesTab();
      });
    });

    $("addTaskForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const rawDeadline = $("taskDeadlineInput").value;
      if (!rawDeadline) {
        showToast("Please select a valid deadline.", "error");
        return;
      }
      const isoDeadline = new Date(rawDeadline).toISOString();
      try {
        const res = await apiFetch("/api/tasks", {
          method: "POST",
          body: JSON.stringify({
            user_id: state.userId,
            title: $("taskTitleInput").value,
            course_id: $("taskCourseSelect").value,
            priority: $("taskPrioritySelect").value,
            deadline: isoDeadline,
            reminder_enabled: $("taskReminderInput").checked,
            reminder_minutes_before: Number($("taskLeadSelect").value),
          }),
        });
        $("taskTitleInput").value = "";
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    $("taskList").addEventListener("change", async (e) => {
      const cb = e.target.closest(".toggle-task-cb");
      if (!cb) return;
      try {
        await apiFetch(`/api/tasks/${cb.dataset.id}`, {
          method: "PATCH",
          body: JSON.stringify({ status: cb.checked ? "completed" : "pending" }),
        });
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    $("taskList").addEventListener("click", async (e) => {
      const delBtn = e.target.closest(".delete-task-btn");
      if (!delBtn) return;
      try {
        const res = await apiFetch(`/api/tasks/${delBtn.dataset.id}`, { method: "DELETE" });
        showToast(res.message);
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // Dismiss reminders
    $("reminderBanner").addEventListener("click", async (e) => {
      const btn = e.target.closest(".dismiss-reminder-btn");
      if (!btn) return;
      try {
        await apiFetch("/api/reminders/dismiss", {
          method: "POST",
          body: JSON.stringify({ dedup_key: btn.dataset.key }),
        });
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    // History filters
    $("historyCourseFilter").addEventListener("change", (e) => {
      state.historyCourse = e.target.value;
      renderHistoryTab();
    });
    $("historyStatusFilter").addEventListener("change", (e) => {
      state.historyStatus = e.target.value;
      renderHistoryTab();
    });

    // Export / Import / Reset Demo
    $("exportJsonBtn").addEventListener("click", async () => {
      try {
        const payload = await apiFetch("/api/export");
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `focusledger-backup-${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(url);
        showToast("Backup JSON downloaded.", "success");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    $("importJsonInput").addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        const res = await apiFetch("/api/import", {
          method: "POST",
          body: JSON.stringify(parsed),
        });
        showToast(res.message, "success");
        await loadBootstrap();
      } catch (err) {
        showToast(err.message || "Invalid JSON backup file.", "error");
      } finally {
        e.target.value = "";
      }
    });

    $("resetDemoBtn").addEventListener("click", async () => {
      if (!window.confirm("Reset all study data back to the clean sample demo dataset?")) return;
      try {
        const res = await apiFetch("/api/reset-demo", { method: "POST" });
        showToast(res.message, "success");
        state.selectedDate = null;
        state.weekRef = null;
        await loadBootstrap();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  // Initialize default deadline input to tomorrow at 18:00 local time
  function setDefaultTaskDeadline() {
    const dt = new Date(Date.now() + 24 * 60 * 60 * 1000);
    dt.setMinutes(0, 0, 0);
    const localIso = new Date(dt.getTime() - dt.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    $("taskDeadlineInput").value = localIso;
  }

  document.addEventListener("DOMContentLoaded", async () => {
    setDefaultTaskDeadline();
    bindEvents();
    if (!state.authToken) {
      setAuthenticated(false);
      return;
    }
    setAuthenticated(true);
    try {
      await loadBootstrap();
    } catch (err) {
      setAuthenticated(false);
    }
  });
})();

/* Interactive Background Parallax */
(function initInteractiveBackground() {
  function mount() {
    const existing = document.getElementById("bgScene");
    if (existing) existing.remove();

    const scene = document.createElement("div");
    scene.id = "bgScene";
    scene.className = "bg-scene";
    scene.setAttribute("aria-hidden", "true");

    scene.innerHTML = `
      <div class="bg-grid"></div>
      <div class="bg-spotlight" id="bgSpotlight"></div>

      <div class="bg-layer" data-depth="16">
        <div class="bg-orb bg-orb-1"></div>
        <div class="bg-orb bg-orb-2"></div>
        <div class="bg-orb bg-orb-3"></div>
        <div class="bg-orb bg-orb-4"></div>
      </div>

      <div class="bg-layer" data-depth="30">
        <div class="bg-shape ring" style="width:84px;height:84px;top:11%;left:9%;animation-duration:15s;"></div>
        <div class="bg-shape pill" style="width:104px;height:32px;top:18%;right:11%;animation-duration:17s;animation-delay:-3s;"></div>
        <div class="bg-shape diamond" style="width:48px;height:48px;bottom:20%;left:12%;animation-duration:18s;animation-delay:-6s;"></div>
        <div class="bg-shape ring-violet" style="width:68px;height:68px;bottom:14%;right:14%;animation-duration:16s;animation-delay:-4s;"></div>
        <div class="bg-shape pill" style="width:76px;height:24px;top:52%;left:4%;animation-duration:19s;animation-delay:-8s;"></div>
      </div>

      <div class="bg-layer" data-depth="48">
        <div class="bg-shape sparkle" style="width:30px;height:30px;top:24%;left:24%;animation-duration:11s;"></div>
        <div class="bg-shape cross" style="width:26px;height:26px;top:38%;right:20%;animation-duration:16s;animation-delay:-2s;"></div>
        <div class="bg-shape sparkle" style="width:24px;height:24px;bottom:28%;right:26%;animation-duration:12s;animation-delay:-5s;"></div>
        <div class="bg-shape diamond" style="width:30px;height:30px;top:14%;left:52%;animation-duration:14s;animation-delay:-7s;"></div>
        <div class="bg-shape cross" style="width:22px;height:22px;bottom:16%;left:42%;animation-duration:15s;animation-delay:-3s;"></div>
        <div class="bg-shape ring" style="width:42px;height:42px;top:64%;right:8%;animation-duration:18s;animation-delay:-9s;"></div>
      </div>

      <div class="bg-layer" data-depth="68">
        <div class="bg-shape dot" style="width:14px;height:14px;top:32%;left:18%;animation-duration:12s;"></div>
        <div class="bg-shape dot" style="width:18px;height:18px;top:58%;right:30%;animation-duration:14s;animation-delay:-2s;"></div>
        <div class="bg-shape dot" style="width:12px;height:12px;top:22%;right:34%;animation-duration:11s;animation-delay:-4s;"></div>
        <div class="bg-shape dot" style="width:16px;height:16px;bottom:34%;left:30%;animation-duration:13s;animation-delay:-6s;"></div>
        <div class="bg-shape sparkle" style="width:20px;height:20px;top:72%;left:20%;animation-duration:10s;animation-delay:-1s;"></div>
        <div class="bg-shape pill" style="width:54px;height:18px;bottom:10%;left:62%;animation-duration:17s;animation-delay:-5s;"></div>
        <div class="bg-shape dot" style="width:11px;height:11px;top:46%;left:76%;animation-duration:12s;animation-delay:-3s;"></div>
      </div>
    `;

    document.body.prepend(scene);

    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const spotlight = document.getElementById("bgSpotlight");
    const layers = Array.from(scene.querySelectorAll(".bg-layer"));

    let targetX = window.innerWidth / 2;
    let targetY = window.innerHeight / 2;
    let currentX = targetX;
    let currentY = targetY;

    window.addEventListener(
      "pointermove",
      (e) => {
        targetX = e.clientX;
        targetY = e.clientY;
      },
      { passive: true }
    );

    function animate() {
      currentX += (targetX - currentX) * 0.085;
      currentY += (targetY - currentY) * 0.085;

      if (spotlight) {
        spotlight.style.transform = `translate3d(${currentX}px, ${currentY}px, 0)`;
      }

      const normX = (currentX / Math.max(window.innerWidth, 1) - 0.5) * 2;
      const normY = (currentY / Math.max(window.innerHeight, 1) - 0.5) * 2;

      for (const layer of layers) {
        const depth = Number(layer.dataset.depth || 20);
        const moveX = (-normX * depth).toFixed(2);
        const moveY = (-normY * depth).toFixed(2);
        layer.style.transform = `translate3d(${moveX}px, ${moveY}px, 0)`;
      }

      requestAnimationFrame(animate);
    }

    requestAnimationFrame(animate);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();

/* Theme Switcher (Light / Dark Mode) */
(function initThemeSwitcher() {
  const KEY = "fl_theme";

  function applyTheme(theme) {
    const mode = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", mode);
    localStorage.setItem(KEY, mode);
    document.querySelectorAll(".theme-toggle-btn").forEach((btn) => {
      btn.textContent = mode === "dark" ? "Light Mode" : "Dark Mode";
      btn.setAttribute("aria-pressed", String(mode === "dark"));
    });
  }

  function mount() {
    const saved = localStorage.getItem(KEY) || "light";
    applyTheme(saved);
    document.querySelectorAll(".theme-toggle-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const current = document.documentElement.getAttribute("data-theme");
        applyTheme(current === "dark" ? "light" : "dark");
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", mount);
  } else {
    mount();
  }
})();
