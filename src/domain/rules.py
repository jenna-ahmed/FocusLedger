"""Pure domain logic for Study Streak & Pomodoro Tracker.

All business rules are implemented as pure, deterministic functions with zero
I/O or database dependencies so they can be thoroughly verified via TDD and BDD.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

FOCUS_DURATION_MINUTES = 25
BREAK_DURATION_MINUTES = 5
MAX_DISTRACTION_NOTE_LENGTH = 280
XP_PER_FOCUS_SESSION = 50
XP_PER_COMPLETED_TASK = 20
XP_PER_BADGE = 100
XP_PER_LEVEL = 250

COMMON_TIMEZONES = [
    "Africa/Cairo",
    "UTC",
    "Europe/London",
    "Europe/Berlin",
    "America/New_York",
    "America/Chicago",
    "America/Los_Angeles",
    "Asia/Riyadh",
    "Asia/Dubai",
    "Asia/Tokyo",
    "Australia/Sydney",
]


def is_valid_timezone(tz_name: str) -> bool:
    """Return True if tz_name is a valid IANA time zone identifier."""
    if not tz_name or not isinstance(tz_name, str):
        return False
    try:
        ZoneInfo(tz_name)
        return True
    except ZoneInfoNotFoundError:
        return False


def resolve_tz(tz_name: str) -> Any:
    """Resolve an IANA time zone name, falling back to UTC if unavailable."""
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, TypeError, ValueError):
        return timezone.utc


def utc_now(now: Optional[datetime] = None) -> datetime:
    """Return a timezone-aware UTC datetime."""
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc)


def parse_iso(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp string into a timezone-aware UTC datetime."""
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_local_date_str(dt: datetime, tz_name: str) -> str:
    """Convert a datetime to YYYY-MM-DD in the user's configured time zone."""
    tz = resolve_tz(tz_name)
    return utc_now(dt).astimezone(tz).date().isoformat()


def get_session_credited_date(session: Dict[str, Any], fallback_tz: str = "UTC") -> str:
    """Return the local calendar date (YYYY-MM-DD) to which a session is credited.

    Documented rule (SSPT-9 & SSPT-10):
    A completed 25-minute focus block is credited to the local date on which the
    session STARTED in the user's configured time zone at start time. Storing
    credited_date on the session ensures changing time zones later never
    duplicates a day or retroactively awards a streak day.
    """
    if session.get("credited_date"):
        return str(session["credited_date"])
    started_at = session.get("started_at")
    if not started_at:
        return ""
    tz_name = session.get("credited_timezone") or fallback_tz
    return to_local_date_str(parse_iso(started_at), tz_name)


def is_eligible_completed_session(session: Dict[str, Any]) -> bool:
    """Return True strictly for valid, uninterrupted 25-minute completed focus sessions.

    Interrupted, running, cancelled, or break sessions contribute 0 sessions and
    0 focus minutes across daily logs, streaks, weekly charts, group challenges,
    and XP/badges.
    """
    return (
        session.get("type", "focus") == "focus"
        and session.get("status") == "Completed"
        and int(session.get("duration_minutes", 0)) == FOCUS_DURATION_MINUTES
    )


def deduplicate_sessions(sessions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Return sessions deduplicated by unique session ID (idempotency guard)."""
    seen = set()
    unique: List[Dict[str, Any]] = []
    for session in sessions:
        sid = session.get("id")
        if not sid or sid in seen:
            continue
        seen.add(sid)
        unique.append(session)
    return unique


def compute_remaining_seconds(
    started_at_iso: str,
    duration_minutes: int,
    now: Optional[datetime] = None,
) -> int:
    """Derive remaining timer seconds from persisted start timestamp (drift-free)."""
    current = utc_now(now)
    started = parse_iso(started_at_iso)
    elapsed = int((current - started).total_seconds())
    total = int(duration_minutes) * 60
    return max(0, total - max(0, elapsed))


def compute_daily_focus_by_course(
    sessions: List[Dict[str, Any]],
    courses: List[Dict[str, Any]],
    target_date: str,
    user_id: Optional[str] = None,
    fallback_tz: str = "UTC",
) -> Dict[str, Any]:
    """Aggregate eligible completed focus minutes grouped by course for a local date."""
    course_lookup = {c["id"]: c for c in courses}
    grouped: Dict[str, Dict[str, Any]] = {}
    total_minutes = 0
    total_sessions = 0

    for session in deduplicate_sessions(sessions):
        if user_id and session.get("user_id") != user_id:
            continue
        if not is_eligible_completed_session(session):
            continue
        if get_session_credited_date(session, fallback_tz) != target_date:
            continue

        cid = session.get("course_id", "unknown")
        course = course_lookup.get(cid, {})
        if cid not in grouped:
            grouped[cid] = {
                "course_id": cid,
                "course_name": course.get("name") or session.get("course_name", "Deleted Course"),
                "course_code": course.get("code") or session.get("course_code", "N/A"),
                "color": course.get("color", "#0F5C4D"),
                "archived": bool(course.get("archived", cid not in course_lookup)),
                "minutes": 0,
                "sessions": 0,
            }
        grouped[cid]["minutes"] += FOCUS_DURATION_MINUTES
        grouped[cid]["sessions"] += 1
        total_minutes += FOCUS_DURATION_MINUTES
        total_sessions += 1

    by_course = sorted(grouped.values(), key=lambda x: (-x["minutes"], x["course_code"]))
    return {
        "date": target_date,
        "total_minutes": total_minutes,
        "total_sessions": total_sessions,
        "by_course": by_course,
        "is_empty": total_sessions == 0,
    }


def compute_streak(
    sessions: List[Dict[str, Any]],
    daily_goal_sessions: int,
    tz_name: str = "UTC",
    user_id: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Calculate current streak, longest streak, and today's daily-goal status.

    Key rules (SSPT-10 & Professor Brief):
    - A local calendar day qualifies only if completed uninterrupted focus
      sessions >= daily_goal_sessions.
    - Missing a full local calendar day resets current_streak to 0.
    - During an ongoing day whose goal is not yet met, an existing streak from
      yesterday is preserved (not prematurely reset before local midnight).
    - Interrupted sessions contribute 0.
    """
    goal = max(1, int(daily_goal_sessions))
    current_utc = utc_now(now)
    today = current_utc.astimezone(resolve_tz(tz_name)).date()

    counts_by_day: Dict[date, int] = {}
    for session in deduplicate_sessions(sessions):
        if user_id and session.get("user_id") != user_id:
            continue
        if not is_eligible_completed_session(session):
            continue
        d_str = get_session_credited_date(session, tz_name)
        if not d_str:
            continue
        try:
            d_obj = date.fromisoformat(d_str)
        except ValueError:
            continue
        counts_by_day[d_obj] = counts_by_day.get(d_obj, 0) + 1

    qualifying_days = sorted(d for d, cnt in counts_by_day.items() if cnt >= goal)
    qualifying_set = set(qualifying_days)

    # Current streak: start from today if today is already met, else yesterday.
    if today in qualifying_set:
        cursor = today
    elif (today - timedelta(days=1)) in qualifying_set:
        cursor = today - timedelta(days=1)
    else:
        cursor = None

    current_streak = 0
    while cursor is not None and cursor in qualifying_set:
        current_streak += 1
        cursor = cursor - timedelta(days=1)

    # Longest historical streak
    longest_streak = 0
    run = 0
    prev_day: Optional[date] = None
    for d in qualifying_days:
        if prev_day is not None and d == prev_day + timedelta(days=1):
            run += 1
        else:
            run = 1
        longest_streak = max(longest_streak, run)
        prev_day = d

    today_sessions = counts_by_day.get(today, 0)
    today_goal_met = today_sessions >= goal
    remaining_today = max(0, goal - today_sessions)

    # Last 14 days history for visual streak calendar
    recent_days = []
    for offset in range(13, -1, -1):
        d = today - timedelta(days=offset)
        cnt = counts_by_day.get(d, 0)
        recent_days.append(
            {
                "date": d.isoformat(),
                "weekday": d.strftime("%a"),
                "sessions": cnt,
                "minutes": cnt * FOCUS_DURATION_MINUTES,
                "goal_met": cnt >= goal,
                "is_today": d == today,
            }
        )

    return {
        "today": today.isoformat(),
        "timezone": tz_name,
        "daily_goal_sessions": goal,
        "daily_goal_minutes": goal * FOCUS_DURATION_MINUTES,
        "today_sessions": today_sessions,
        "today_minutes": today_sessions * FOCUS_DURATION_MINUTES,
        "today_goal_met": today_goal_met,
        "remaining_sessions_today": remaining_today,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "total_qualifying_days": len(qualifying_days),
        "recent_days": recent_days,
    }


def get_local_week_bounds(
    tz_name: str = "UTC",
    reference_date: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Tuple[date, date]:
    """Return (monday, sunday) local calendar dates for the target week."""
    if reference_date:
        ref = date.fromisoformat(reference_date)
    else:
        ref = utc_now(now).astimezone(resolve_tz(tz_name)).date()
    monday = ref - timedelta(days=ref.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


def compute_weekly_stats(
    sessions: List[Dict[str, Any]],
    tz_name: str = "UTC",
    user_id: Optional[str] = None,
    reference_date: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Aggregate eligible focus minutes by day across a Monday-Sunday local week."""
    monday, sunday = get_local_week_bounds(tz_name, reference_date, now)
    day_counts: Dict[str, int] = {}

    for session in deduplicate_sessions(sessions):
        if user_id and session.get("user_id") != user_id:
            continue
        if not is_eligible_completed_session(session):
            continue
        d_str = get_session_credited_date(session, tz_name)
        if monday.isoformat() <= d_str <= sunday.isoformat():
            day_counts[d_str] = day_counts.get(d_str, 0) + 1

    days = []
    total_sessions = 0
    for i in range(7):
        d = monday + timedelta(days=i)
        d_iso = d.isoformat()
        cnt = day_counts.get(d_iso, 0)
        total_sessions += cnt
        days.append(
            {
                "date": d_iso,
                "label": d.strftime("%a"),
                "day_num": d.strftime("%d %b"),
                "sessions": cnt,
                "minutes": cnt * FOCUS_DURATION_MINUTES,
            }
        )

    return {
        "week_start": monday.isoformat(),
        "week_end": sunday.isoformat(),
        "timezone": tz_name,
        "days": days,
        "total_sessions": total_sessions,
        "total_minutes": total_sessions * FOCUS_DURATION_MINUTES,
        "is_empty": total_sessions == 0,
    }


def compute_group_challenge(
    group: Dict[str, Any],
    sessions: List[Dict[str, Any]],
    tz_name: str = "UTC",
    reference_date: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Calculate a study group's weekly challenge totals and member leaderboard.

    Enforces SSPT-13 acceptance criteria:
    - Only eligible completed 25-minute focus sessions count.
    - Interrupted sessions contribute 0.
    - Duplicate session events are counted at most once (idempotent by ID).
    - Sessions are counted only if within the challenge week AND started on or
      after the member's effective joined_at timestamp.
    """
    monday, sunday = get_local_week_bounds(tz_name, reference_date, now)
    week_start_iso = monday.isoformat()
    week_end_iso = sunday.isoformat()

    members_by_id = {m["user_id"]: m for m in group.get("members", [])}
    contributions: Dict[str, Dict[str, Any]] = {
        uid: {
            "user_id": uid,
            "display_name": m.get("display_name", uid),
            "role": m.get("role", "member"),
            "joined_at": m.get("joined_at", ""),
            "sessions": 0,
            "minutes": 0,
        }
        for uid, m in members_by_id.items()
    }

    counted_ids: List[str] = []
    for session in deduplicate_sessions(sessions):
        if not is_eligible_completed_session(session):
            continue
        uid = session.get("user_id")
        if uid not in members_by_id:
            continue

        credited = get_session_credited_date(session, tz_name)
        if not (week_start_iso <= credited <= week_end_iso):
            continue

        # Membership eligibility: session must start at or after joined_at
        joined_at_str = members_by_id[uid].get("joined_at")
        started_at_str = session.get("started_at")
        if joined_at_str and started_at_str:
            if parse_iso(started_at_str) < parse_iso(joined_at_str):
                continue

        contributions[uid]["sessions"] += 1
        contributions[uid]["minutes"] += FOCUS_DURATION_MINUTES
        counted_ids.append(session["id"])

    leaderboard = sorted(
        contributions.values(),
        key=lambda item: (-item["minutes"], item["display_name"].lower()),
    )
    total_sessions = sum(item["sessions"] for item in leaderboard)
    total_minutes = total_sessions * FOCUS_DURATION_MINUTES
    goal_minutes = max(25, int(group.get("weekly_goal_minutes", 300)))
    progress_percent = min(100, round((total_minutes / goal_minutes) * 100))

    return {
        "group_id": group["id"],
        "group_name": group["name"],
        "week_start": week_start_iso,
        "week_end": week_end_iso,
        "weekly_goal_minutes": goal_minutes,
        "total_sessions": total_sessions,
        "total_minutes": total_minutes,
        "progress_percent": progress_percent,
        "goal_reached": total_minutes >= goal_minutes,
        "leaderboard": leaderboard,
        "counted_session_ids": counted_ids,
    }


def compute_gamification(
    sessions: List[Dict[str, Any]],
    tasks: List[Dict[str, Any]],
    streak_info: Dict[str, Any],
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Compute idempotent XP, level, and achievement badges (SSPT-15).

    Interrupted sessions award zero XP and zero badge progress.
    """
    unique_sessions = [
        s
        for s in deduplicate_sessions(sessions)
        if (not user_id or s.get("user_id") == user_id)
        and is_eligible_completed_session(s)
    ]
    completed_tasks = [
        t
        for t in tasks
        if (not user_id or t.get("user_id") == user_id)
        and t.get("status") == "completed"
    ]

    completed_session_count = len(unique_sessions)
    completed_task_count = len(completed_tasks)
    longest_streak = int(streak_info.get("longest_streak", 0))
    total_qualifying_days = int(streak_info.get("total_qualifying_days", 0))

    badge_defs = [
        {
            "id": "first_focus",
            "title": "First Spark",
            "description": "Complete your first uninterrupted 25-minute Pomodoro session.",
            "unlocked": completed_session_count >= 1,
            "progress": f"{min(completed_session_count, 1)}/1 sessions",
        },
        {
            "id": "goal_crusher",
            "title": "Goal Met",
            "description": "Achieve your daily focus goal on at least one local day.",
            "unlocked": total_qualifying_days >= 1,
            "progress": f"{min(total_qualifying_days, 1)}/1 days",
        },
        {
            "id": "streak_3",
            "title": "3-Day Momentum",
            "description": "Maintain a 3-day consecutive study streak.",
            "unlocked": longest_streak >= 3,
            "progress": f"{min(longest_streak, 3)}/3 days",
        },
        {
            "id": "streak_7",
            "title": "Week-Long Scholar",
            "description": "Maintain a 7-day consecutive study streak.",
            "unlocked": longest_streak >= 7,
            "progress": f"{min(longest_streak, 7)}/7 days",
        },
        {
            "id": "deep_work_10",
            "title": "Deep Focus X",
            "description": "Complete 10 uninterrupted Pomodoro focus sessions.",
            "unlocked": completed_session_count >= 10,
            "progress": f"{min(completed_session_count, 10)}/10 sessions",
        },
        {
            "id": "task_master",
            "title": "Task Finisher",
            "description": "Complete 3 planned study tasks.",
            "unlocked": completed_task_count >= 3,
            "progress": f"{min(completed_task_count, 3)}/3 tasks",
        },
    ]

    unlocked_count = sum(1 for b in badge_defs if b["unlocked"])
    total_xp = (
        completed_session_count * XP_PER_FOCUS_SESSION
        + completed_task_count * XP_PER_COMPLETED_TASK
        + unlocked_count * XP_PER_BADGE
    )
    level = 1 + (total_xp // XP_PER_LEVEL)
    xp_in_level = total_xp % XP_PER_LEVEL
    xp_to_next = XP_PER_LEVEL - xp_in_level

    return {
        "total_xp": total_xp,
        "level": level,
        "xp_in_level": xp_in_level,
        "xp_per_level": XP_PER_LEVEL,
        "xp_to_next_level": xp_to_next,
        "completed_sessions": completed_session_count,
        "completed_tasks": completed_task_count,
        "unlocked_badges_count": unlocked_count,
        "total_badges_count": len(badge_defs),
        "badges": badge_defs,
    }


def evaluate_due_reminders(
    tasks: List[Dict[str, Any]],
    now: Optional[datetime] = None,
    delivered_keys: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Return due study task reminders respecting status, toggle, and deduplication (SSPT-16)."""
    current = utc_now(now)
    already_delivered = set(delivered_keys or [])
    due: List[Dict[str, Any]] = []

    for task in tasks:
        if task.get("status") == "completed":
            continue
        if not task.get("reminder_enabled", True):
            continue
        deadline_str = task.get("deadline")
        if not deadline_str:
            continue
        try:
            deadline_dt = parse_iso(deadline_str)
        except ValueError:
            continue

        lead_minutes = max(5, int(task.get("reminder_minutes_before", 60)))
        trigger_at = deadline_dt - timedelta(minutes=lead_minutes)
        dedup_key = f"{task['id']}:{deadline_str}"

        if dedup_key in already_delivered:
            continue

        # Due if current time is at/after trigger time and not older than 48h past deadline
        if trigger_at <= current <= deadline_dt + timedelta(hours=48):
            minutes_until = int((deadline_dt - current).total_seconds() // 60)
            due.append(
                {
                    "task_id": task["id"],
                    "title": task["title"],
                    "course_id": task.get("course_id", ""),
                    "priority": task.get("priority", "Medium"),
                    "deadline": deadline_str,
                    "overdue": current > deadline_dt,
                    "minutes_until": minutes_until,
                    "dedup_key": dedup_key,
                }
            )

    due.sort(key=lambda r: r["deadline"])
    return due
