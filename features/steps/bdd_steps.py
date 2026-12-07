"""Executable Gherkin step definitions for Study Streak & Pomodoro Tracker."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from src.domain.rules import (
    FOCUS_DURATION_MINUTES,
    compute_daily_focus_by_course,
    compute_gamification,
    compute_group_challenge,
    compute_streak,
    evaluate_due_reminders,
    parse_iso,
    to_local_date_str,
)


class BDDContext:
    def __init__(self) -> None:
        self.daily_goal = 2
        self.timezone = "Africa/Cairo"
        self.courses: List[Dict[str, Any]] = []
        self.sessions: List[Dict[str, Any]] = []
        self.group: Dict[str, Any] = {}
        self.tasks: List[Dict[str, Any]] = []
        self.last_eval_date = "2026-12-03"


def execute_step(ctx: BDDContext, step_text: str) -> None:
    """Match and execute a single Gherkin step against BDDContext."""
    text = re.sub(r"^(Given|When|Then|And|But)\s+", "", step_text.strip())

    m = re.fullmatch(r'a student with daily goal (\d+) sessions in timezone "([^"]+)"', text)
    if m:
        ctx.daily_goal = int(m.group(1))
        ctx.timezone = m.group(2)
        return

    m = re.fullmatch(r'the student has a course "([^"]+)" named "([^"]+)"', text)
    if m:
        ctx.courses.append({"id": m.group(1), "code": m.group(1), "name": m.group(2), "color": "#0F5C4D"})
        return

    m = re.fullmatch(
        r'the student completes (\d+) uninterrupted focus sessions on "([^"]+)" for "([^"]+)"', text
    )
    if m:
        count, d_str, code = int(m.group(1)), m.group(2), m.group(3)
        for i in range(count):
            ctx.sessions.append(
                {
                    "id": f"s-{uuid.uuid4().hex[:8]}",
                    "user_id": "student-1",
                    "course_id": code,
                    "course_code": code,
                    "course_name": code,
                    "type": "focus",
                    "duration_minutes": FOCUS_DURATION_MINUTES,
                    "status": "Completed",
                    "started_at": f"{d_str}T1{i}:00:00Z",
                    "credited_date": d_str,
                    "credited_timezone": ctx.timezone,
                }
            )
        ctx.last_eval_date = d_str
        return

    m = re.fullmatch(r'the student interrupts (\d+) focus sessions on "([^"]+)" for "([^"]+)"', text)
    if m:
        count, d_str, code = int(m.group(1)), m.group(2), m.group(3)
        for i in range(count):
            ctx.sessions.append(
                {
                    "id": f"int-{uuid.uuid4().hex[:8]}",
                    "user_id": "student-1",
                    "course_id": code,
                    "course_code": code,
                    "course_name": code,
                    "type": "focus",
                    "duration_minutes": FOCUS_DURATION_MINUTES,
                    "status": "Interrupted",
                    "started_at": f"{d_str}T1{i}:30:00Z",
                    "credited_date": d_str,
                    "credited_timezone": ctx.timezone,
                }
            )
        return

    m = re.fullmatch(r'the student completes a session starting at "([^"]+)" for "([^"]+)"', text)
    if m:
        ts, code = m.group(1), m.group(2)
        d_str = to_local_date_str(parse_iso(ts), ctx.timezone)
        ctx.sessions.append(
            {
                "id": f"mid-{uuid.uuid4().hex[:8]}",
                "user_id": "student-1",
                "course_id": code,
                "course_code": code,
                "course_name": code,
                "type": "focus",
                "duration_minutes": FOCUS_DURATION_MINUTES,
                "status": "Completed",
                "started_at": ts,
                "credited_date": d_str,
                "credited_timezone": ctx.timezone,
            }
        )
        return

    m = re.fullmatch(
        r'the daily focus total on "([^"]+)" for "([^"]+)" should be (\d+) minutes', text
    )
    if m:
        d_str, code, expected = m.group(1), m.group(2), int(m.group(3))
        daily = compute_daily_focus_by_course(ctx.sessions, ctx.courses, d_str, user_id="student-1")
        row = next((r for r in daily["by_course"] if r["course_id"] == code), None)
        actual = row["minutes"] if row else 0
        assert actual == expected, f"Expected {expected} min for {code} on {d_str}, got {actual}"
        return

    m = re.fullmatch(r'the current streak evaluated on "([^"]+)" should be (\d+) days?', text)
    if m:
        d_str, expected = m.group(1), int(m.group(2))
        now = datetime.fromisoformat(f"{d_str}T14:00:00+00:00")
        res = compute_streak(ctx.sessions, ctx.daily_goal, tz_name=ctx.timezone, user_id="student-1", now=now)
        assert res["current_streak"] == expected, f"Expected streak {expected}, got {res['current_streak']}"
        return

    m = re.fullmatch(r'a study group "([^"]+)" with weekly goal (\d+) minutes', text)
    if m:
        ctx.group = {
            "id": "grp-bdd",
            "name": m.group(1),
            "weekly_goal_minutes": int(m.group(2)),
            "members": [],
        }
        return

    m = re.fullmatch(r'member "([^"]+)" joined at "([^"]+)"', text)
    if m:
        ctx.group["members"].append(
            {"user_id": m.group(1), "display_name": m.group(1), "joined_at": m.group(2)}
        )
        return

    m = re.fullmatch(r'member "([^"]+)" completes (\d+) focus sessions on "([^"]+)"', text)
    if m:
        uid, count, d_str = m.group(1), int(m.group(2)), m.group(3)
        for i in range(count):
            ctx.sessions.append(
                {
                    "id": f"grp-s-{uuid.uuid4().hex[:8]}",
                    "user_id": uid,
                    "course_id": "crs",
                    "type": "focus",
                    "duration_minutes": FOCUS_DURATION_MINUTES,
                    "status": "Completed",
                    "started_at": f"{d_str}T1{i}:00:00Z",
                    "credited_date": d_str,
                    "credited_timezone": ctx.timezone,
                }
            )
        return

    m = re.fullmatch(r'member "([^"]+)" (completes|interrupts) a session starting at "([^"]+)"', text)
    if m:
        uid, action, ts = m.group(1), m.group(2), m.group(3)
        status = "Completed" if action == "completes" else "Interrupted"
        d_str = to_local_date_str(parse_iso(ts), ctx.timezone)
        ctx.sessions.append(
            {
                "id": f"grp-ts-{uuid.uuid4().hex[:8]}",
                "user_id": uid,
                "course_id": "crs",
                "type": "focus",
                "duration_minutes": FOCUS_DURATION_MINUTES,
                "status": status,
                "started_at": ts,
                "credited_date": d_str,
                "credited_timezone": ctx.timezone,
            }
        )
        return

    m = re.fullmatch(r'member "([^"]+)" submits duplicate completion for session "([^"]+)" on "([^"]+)"', text)
    if m:
        uid, sid, d_str = m.group(1), m.group(2), m.group(3)
        event = {
            "id": sid,
            "user_id": uid,
            "course_id": "crs",
            "type": "focus",
            "duration_minutes": FOCUS_DURATION_MINUTES,
            "status": "Completed",
            "started_at": f"{d_str}T10:00:00Z",
            "credited_date": d_str,
            "credited_timezone": ctx.timezone,
        }
        ctx.sessions.append(event)
        ctx.sessions.append(dict(event))
        return

    m = re.fullmatch(r'the weekly group challenge total for week "([^"]+)" should be (\d+) minutes', text)
    if m:
        ref_date, expected = m.group(1), int(m.group(2))
        res = compute_group_challenge(ctx.group, ctx.sessions, tz_name=ctx.timezone, reference_date=ref_date)
        assert res["total_minutes"] == expected, f"Expected {expected} min, got {res['total_minutes']}"
        return

    m = re.fullmatch(r'the student total XP should be (\d+)', text)
    if m:
        expected = int(m.group(1))
        now = datetime.fromisoformat(f"{ctx.last_eval_date}T14:00:00+00:00")
        streak = compute_streak(ctx.sessions, ctx.daily_goal, tz_name=ctx.timezone, user_id="student-1", now=now)
        gam = compute_gamification(ctx.sessions, ctx.tasks, streak, user_id="student-1")
        assert gam["total_xp"] == expected, f"Expected {expected} XP, got {gam['total_xp']}"
        return

    m = re.fullmatch(
        r'a (pending|completed) task "([^"]+)" due at "([^"]+)" with (\d+) minute reminder', text
    )
    if m:
        status, title, deadline, lead = m.group(1), m.group(2), m.group(3), int(m.group(4))
        ctx.tasks.append(
            {
                "id": f"t-{len(ctx.tasks) + 1}",
                "title": title,
                "priority": "High",
                "deadline": deadline,
                "status": status,
                "reminder_enabled": True,
                "reminder_minutes_before": lead,
            }
        )
        return

    m = re.fullmatch(r'evaluating reminders at "([^"]+)" should produce (\d+) reminders?', text)
    if m:
        ts, expected = m.group(1), int(m.group(2))
        due = evaluate_due_reminders(ctx.tasks, now=parse_iso(ts))
        assert len(due) == expected, f"Expected {expected} reminder(s), got {len(due)}"
        return

    raise NotImplementedError(f"Unmatched Gherkin step: {step_text}")
