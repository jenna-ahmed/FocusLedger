"""Lightweight Python HTTP Server & REST API for Study Streak & Pomodoro Tracker.

Built exclusively on the Python 3 standard library (no database, no SQL, zero
mandatory third-party packages) so it runs reliably on any clean machine.
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import secrets
import uuid
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from src.domain.rules import (
    BREAK_DURATION_MINUTES,
    COMMON_TIMEZONES,
    FOCUS_DURATION_MINUTES,
    MAX_DISTRACTION_NOTE_LENGTH,
    compute_daily_focus_by_course,
    compute_gamification,
    compute_group_challenge,
    compute_remaining_seconds,
    compute_streak,
    compute_weekly_stats,
    evaluate_due_reminders,
    is_valid_timezone,
    parse_iso,
    to_local_date_str,
)
from src.storage.json_store import JsonStore, hash_password, verify_password

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(SRC_DIR, "templates")
STATIC_DIR = os.path.join(SRC_DIR, "static")


def _utc_iso(now: Optional[datetime] = None) -> str:
    dt = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


class StudyTrackerApp:
    """Application service layer wiring domain rules to JSON file storage."""

    def __init__(self, store: JsonStore) -> None:
        self.store = store

    @staticmethod
    def _public_user(user: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in user.items() if k not in ("password_hash", "password_salt")}

    def resolve_token_user_id(self, token: Optional[str]) -> Optional[str]:
        if not token:
            return None
        return self.store.read().get("auth_tokens", {}).get(token)

    def register_user(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        display_name = str(payload.get("display_name", "")).strip()
        username = str(payload.get("username", "")).strip().lower()
        password = str(payload.get("password", ""))
        tz_name = str(payload.get("timezone", "Africa/Cairo")).strip() or "Africa/Cairo"

        if len(display_name) < 2 or len(display_name) > 50:
            return 400, {"error": "Full name must be between 2 and 50 characters."}
        if not re.fullmatch(r"[a-z0-9_.-]{3,24}", username):
            return 400, {"error": "Username must be 3-24 characters (letters, numbers, ., _, -)."}
        if len(password) < 6:
            return 400, {"error": "Password must be at least 6 characters."}
        if not is_valid_timezone(tz_name):
            tz_name = "Africa/Cairo"
        if any(u.get("username", "").lower() == username for u in state["users"]):
            return 409, {"error": f"Username '{username}' is already taken."}

        salt_hex, pw_hash = hash_password(password)
        new_user = {
            "id": f"student-{uuid.uuid4().hex[:8]}",
            "username": username,
            "display_name": display_name,
            "role": "Student",
            "daily_goal_sessions": 2,
            "timezone": tz_name,
            "reminders_enabled": True,
            "password_salt": salt_hex,
            "password_hash": pw_hash,
        }
        token = secrets.token_urlsafe(32)
        state["users"].append(new_user)
        state.setdefault("auth_tokens", {})[token] = new_user["id"]
        self.store.write(state)
        return 201, {
            "token": token,
            "user": self._public_user(new_user),
            "message": f"Welcome, {display_name}! Account created.",
        }

    def login_user(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        username = str(payload.get("username", "")).strip().lower()
        password = str(payload.get("password", ""))
        user = next((u for u in state["users"] if u.get("username", "").lower() == username), None)
        if not user or not verify_password(password, user.get("password_salt", ""), user.get("password_hash", "")):
            return 401, {"error": "Invalid username or password."}
        token = secrets.token_urlsafe(32)
        state.setdefault("auth_tokens", {})[token] = user["id"]
        self.store.write(state)
        return 200, {
            "token": token,
            "user": self._public_user(user),
            "message": f"Signed in as {user['display_name']}.",
        }

    def logout_user(self, token: Optional[str]) -> Tuple[int, Dict[str, Any]]:
        if token:
            state = self.store.read()
            if token in state.get("auth_tokens", {}):
                del state["auth_tokens"][token]
                self.store.write(state)
        return 200, {"message": "Signed out."}

    def _get_user(self, state: Dict[str, Any], user_id: Optional[str]) -> Dict[str, Any]:
        users = state.get("users", [])
        if not users:
            raise ValueError("No user profiles available.")
        if user_id:
            for u in users:
                if u["id"] == user_id:
                    return u
        return users[0]

    def _find_active_session(self, state: Dict[str, Any], user_id: str) -> Optional[Dict[str, Any]]:
        for s in state.get("sessions", []):
            if s.get("user_id") == user_id and s.get("status") == "Running":
                return s
        return None

    def get_bootstrap(
        self,
        user_id: Optional[str] = None,
        target_date: Optional[str] = None,
        week_ref: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        state = self.store.read()
        user = self._get_user(state, user_id)
        uid = user["id"]
        tz_name = user.get("timezone", "Africa/Cairo")
        current_dt = now or datetime.now(timezone.utc)
        today_local = to_local_date_str(current_dt, tz_name)
        selected_date = target_date or today_local

        user_courses = [c for c in state["courses"] if c.get("user_id") == uid]
        all_sessions = state["sessions"]
        user_sessions = [s for s in all_sessions if s.get("user_id") == uid]
        user_tasks = [t for t in state["tasks"] if t.get("user_id") == uid]

        active_session = self._find_active_session(state, uid)
        active_payload = None
        if active_session:
            rem = compute_remaining_seconds(
                active_session["started_at"],
                active_session["duration_minutes"],
                now=current_dt,
            )
            active_payload = {**active_session, "remaining_seconds": rem}

        daily_focus = compute_daily_focus_by_course(
            user_sessions, user_courses, selected_date, user_id=uid, fallback_tz=tz_name
        )
        streak = compute_streak(
            user_sessions,
            user.get("daily_goal_sessions", 2),
            tz_name=tz_name,
            user_id=uid,
            now=current_dt,
        )
        weekly = compute_weekly_stats(
            user_sessions,
            tz_name=tz_name,
            user_id=uid,
            reference_date=week_ref,
            now=current_dt,
        )
        gamification = compute_gamification(user_sessions, user_tasks, streak, user_id=uid)

        groups_payload = []
        for g in state["groups"]:
            challenge = compute_group_challenge(
                g, all_sessions, tz_name=tz_name, reference_date=week_ref, now=current_dt
            )
            is_member = any(m["user_id"] == uid for m in g.get("members", []))
            groups_payload.append(
                {
                    "id": g["id"],
                    "name": g["name"],
                    "description": g.get("description", ""),
                    "is_private": bool(g.get("is_private", False)),
                    "invite_code": g.get("invite_code", "") if is_member else "",
                    "max_members": int(g.get("max_members", 6)),
                    "member_count": len(g.get("members", [])),
                    "is_member": is_member,
                    "is_full": len(g.get("members", [])) >= int(g.get("max_members", 6)),
                    "weekly_goal_minutes": int(g.get("weekly_goal_minutes", 300)),
                    "created_by": g.get("created_by", ""),
                    "challenge": challenge,
                }
            )

        reminders = []
        if user.get("reminders_enabled", True):
            reminders = evaluate_due_reminders(
                user_tasks,
                now=current_dt,
                delivered_keys=state.get("delivered_reminders", []),
            )

        history = sorted(
            user_sessions,
            key=lambda s: s.get("started_at", ""),
            reverse=True,
        )

        return {
            "server_time_utc": _utc_iso(current_dt),
            "user": self._public_user(user),
            "users": [
                {"id": u["id"], "display_name": u["display_name"], "role": u.get("role", "Student")}
                for u in state["users"]
            ],
            "timezones": COMMON_TIMEZONES,
            "courses": user_courses,
            "active_session": active_payload,
            "daily_focus": daily_focus,
            "streak": streak,
            "weekly_stats": weekly,
            "groups": groups_payload,
            "tasks": sorted(user_tasks, key=lambda t: (t.get("status") == "completed", t.get("deadline", ""))),
            "due_reminders": reminders,
            "gamification": gamification,
            "session_history": history,
        }

    def update_profile(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))

        if "daily_goal_sessions" in payload:
            try:
                goal = int(payload["daily_goal_sessions"])
            except (TypeError, ValueError):
                return 400, {"error": "Daily goal must be a whole number between 1 and 12."}
            if goal < 1 or goal > 12:
                return 400, {"error": "Daily goal must be between 1 and 12 focus sessions."}
            user["daily_goal_sessions"] = goal

        if "timezone" in payload:
            tz_name = str(payload["timezone"]).strip()
            if not is_valid_timezone(tz_name):
                return 400, {"error": f"Invalid IANA time zone: '{tz_name}'."}
            user["timezone"] = tz_name

        if "reminders_enabled" in payload:
            user["reminders_enabled"] = bool(payload["reminders_enabled"])

        self.store.write(state)
        return 200, {"user": self._public_user(user), "message": "Settings updated."}

    def create_course(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))
        uid = user["id"]

        code = str(payload.get("code", "")).strip().upper()
        name = str(payload.get("name", "")).strip()
        color = str(payload.get("color", "#0F5C4D")).strip() or "#0F5C4D"

        errors = {}
        if not code:
            errors["code"] = "Course code is required (e.g., SET 312)."
        elif len(code) > 20:
            errors["code"] = "Course code must be 20 characters or fewer."
        if not name:
            errors["name"] = "Course name is required."
        elif len(name) > 80:
            errors["name"] = "Course name must be 80 characters or fewer."
        if errors:
            return 400, {"error": "Please fix the highlighted course fields.", "fields": errors}

        for existing in state["courses"]:
            if existing.get("user_id") == uid and existing.get("code", "").upper() == code:
                return 409, {
                    "error": f"A course with code '{code}' already exists in your list.",
                    "fields": {"code": "Duplicate course code."},
                }

        course = {
            "id": f"crs-{uuid.uuid4().hex[:8]}",
            "user_id": uid,
            "code": code,
            "name": name,
            "color": color,
            "archived": False,
            "created_at": _utc_iso(),
        }
        state["courses"].append(course)
        self.store.write(state)
        return 201, {"course": course, "message": f"Course {code} added."}

    def update_course(self, course_id: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        target = next((c for c in state["courses"] if c["id"] == course_id), None)
        if not target:
            return 404, {"error": "Course not found."}

        if "code" in payload:
            new_code = str(payload["code"]).strip().upper()
            if not new_code:
                return 400, {"error": "Course code cannot be empty."}
            duplicate = any(
                c["id"] != course_id
                and c["user_id"] == target["user_id"]
                and c["code"].upper() == new_code
                for c in state["courses"]
            )
            if duplicate:
                return 409, {"error": f"Course code '{new_code}' is already in use."}
            target["code"] = new_code

        if "name" in payload:
            new_name = str(payload["name"]).strip()
            if not new_name:
                return 400, {"error": "Course name cannot be empty."}
            target["name"] = new_name

        if "color" in payload:
            target["color"] = str(payload["color"]).strip() or target["color"]

        if "archived" in payload:
            target["archived"] = bool(payload["archived"])

        self.store.write(state)
        return 200, {"course": target, "message": "Course updated."}

    def delete_course(self, course_id: str) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        target = next((c for c in state["courses"] if c["id"] == course_id), None)
        if not target:
            return 404, {"error": "Course not found."}

        has_sessions = any(s.get("course_id") == course_id for s in state["sessions"])
        if has_sessions:
            # Preserve historical focus totals by archiving instead of erasing history
            target["archived"] = True
            self.store.write(state)
            return 200, {
                "course": target,
                "archived": True,
                "message": f"{target['code']} archived to preserve historical study minutes.",
            }

        state["courses"] = [c for c in state["courses"] if c["id"] != course_id]
        self.store.write(state)
        return 200, {"deleted": True, "message": f"{target['code']} removed."}

    def start_session(self, payload: Dict[str, Any], now: Optional[datetime] = None) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))
        uid = user["id"]
        tz_name = user.get("timezone", "Africa/Cairo")
        session_type = str(payload.get("type", "focus")).strip().lower()
        if session_type not in ("focus", "break"):
            return 400, {"error": "Session type must be 'focus' or 'break'."}

        if self._find_active_session(state, uid):
            return 409, {"error": "A session is already running. Complete or interrupt it first."}

        course = None
        if session_type == "focus":
            course_id = str(payload.get("course_id", "")).strip()
            if not course_id:
                return 400, {"error": "Please select a course before starting a Pomodoro focus session."}
            course = next(
                (
                    c
                    for c in state["courses"]
                    if c["id"] == course_id and c["user_id"] == uid and not c.get("archived")
                ),
                None,
            )
            if not course:
                return 400, {"error": "Selected course is not available. Please choose an active course."}

        current_dt = now or datetime.now(timezone.utc)
        duration = FOCUS_DURATION_MINUTES if session_type == "focus" else BREAK_DURATION_MINUTES
        session = {
            "id": f"ses-{uuid.uuid4().hex[:10]}",
            "user_id": uid,
            "course_id": course["id"] if course else None,
            "course_code": course["code"] if course else "BREAK",
            "course_name": course["name"] if course else "5-Minute Break",
            "type": session_type,
            "duration_minutes": duration,
            "status": "Running",
            "started_at": _utc_iso(current_dt),
            "ended_at": None,
            "credited_date": to_local_date_str(current_dt, tz_name),
            "credited_timezone": tz_name,
            "distraction_notes": [],
        }
        state["sessions"].append(session)
        self.store.write(state)
        return 201, {
            "session": {**session, "remaining_seconds": duration * 60},
            "message": f"{duration}-minute {'focus' if session_type == 'focus' else 'break'} session started.",
        }

    def complete_session(
        self, session_id: str, payload: Dict[str, Any], now: Optional[datetime] = None
    ) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        session = next((s for s in state["sessions"] if s["id"] == session_id), None)
        if not session:
            return 404, {"error": "Session not found."}

        # Idempotent completion: if already Completed, return 200 without duplicating anything
        if session["status"] == "Completed":
            return 200, {"session": session, "message": "Session already completed."}

        if session["status"] != "Running":
            return 409, {"error": f"Cannot complete a session with status '{session['status']}'."}

        current_dt = now or datetime.now(timezone.utc)
        demo_fast_forward = bool(payload.get("demo_fast_forward", False))
        remaining = compute_remaining_seconds(
            session["started_at"], session["duration_minutes"], now=current_dt
        )
        if remaining > 0 and not demo_fast_forward:
            return 400, {
                "error": f"Timer has {remaining} seconds remaining. Wait until 00:00 or interrupt the session.",
                "remaining_seconds": remaining,
            }

        session["status"] = "Completed"
        session["ended_at"] = _utc_iso(current_dt)
        self.store.write(state)
        return 200, {
            "session": session,
            "message": (
                "Focus session completed! 25 focus minutes credited."
                if session["type"] == "focus"
                else "5-minute break completed."
            ),
        }

    def interrupt_session(
        self, session_id: str, now: Optional[datetime] = None
    ) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        session = next((s for s in state["sessions"] if s["id"] == session_id), None)
        if not session:
            return 404, {"error": "No active session found to interrupt."}

        if session["status"] != "Running":
            return 400, {"error": "There is no active running session to interrupt."}

        current_dt = now or datetime.now(timezone.utc)
        session["status"] = "Interrupted"
        session["ended_at"] = _utc_iso(current_dt)
        self.store.write(state)
        return 200, {
            "session": session,
            "message": "Session interrupted. Zero focus minutes were credited.",
        }

    def add_distraction_note(
        self, session_id: str, payload: Dict[str, Any], now: Optional[datetime] = None
    ) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        session = next((s for s in state["sessions"] if s["id"] == session_id), None)
        if not session:
            return 404, {"error": "Session not found."}

        text = str(payload.get("text", "")).strip()
        if not text:
            return 400, {"error": "Distraction note cannot be empty."}
        if len(text) > MAX_DISTRACTION_NOTE_LENGTH:
            return 400, {
                "error": f"Distraction note cannot exceed {MAX_DISTRACTION_NOTE_LENGTH} characters."
            }

        note = {
            "id": f"note-{uuid.uuid4().hex[:8]}",
            "text": text,
            "created_at": _utc_iso(now),
        }
        session.setdefault("distraction_notes", []).append(note)
        self.store.write(state)
        return 201, {"note": note, "session": session, "message": "Distraction note saved."}

    def create_group(self, payload: Dict[str, Any], now: Optional[datetime] = None) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))

        name = str(payload.get("name", "")).strip()
        description = str(payload.get("description", "")).strip()
        is_private = bool(payload.get("is_private", False))
        invite_code = str(payload.get("invite_code", "")).strip().upper()
        try:
            max_members = int(payload.get("max_members", 6))
            weekly_goal = int(payload.get("weekly_goal_minutes", 300))
        except (TypeError, ValueError):
            return 400, {"error": "Max members and weekly goal must be valid numbers."}

        if not name or len(name) < 3:
            return 400, {"error": "Group name must be at least 3 characters."}
        if max_members < 2 or max_members > 50:
            return 400, {"error": "Max members must be between 2 and 50."}
        if weekly_goal < 25 or weekly_goal > 10000:
            return 400, {"error": "Weekly group goal must be between 25 and 10,000 minutes."}

        if not invite_code:
            invite_code = uuid.uuid4().hex[:6].upper()

        now_iso = _utc_iso(now)
        group = {
            "id": f"grp-{uuid.uuid4().hex[:8]}",
            "name": name,
            "description": description or "Collaborative weekly Pomodoro study group.",
            "invite_code": invite_code,
            "is_private": is_private,
            "max_members": max_members,
            "weekly_goal_minutes": weekly_goal,
            "created_by": user["id"],
            "created_at": now_iso,
            "members": [
                {
                    "user_id": user["id"],
                    "display_name": user["display_name"],
                    "role": "owner",
                    "joined_at": now_iso,
                }
            ],
        }
        state["groups"].append(group)
        self.store.write(state)
        return 201, {"group": group, "message": f"Study group '{name}' created."}

    def join_group(
        self, group_id: str, payload: Dict[str, Any], now: Optional[datetime] = None
    ) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))
        group = next((g for g in state["groups"] if g["id"] == group_id), None)
        if not group:
            return 404, {"error": "Study group not found."}

        if any(m["user_id"] == user["id"] for m in group.get("members", [])):
            return 409, {"error": "You are already a member of this study group."}

        if len(group.get("members", [])) >= int(group.get("max_members", 6)):
            return 403, {"error": "This study group is currently full."}

        if group.get("is_private"):
            provided_code = str(payload.get("invite_code", "")).strip().upper()
            if not provided_code or provided_code != group.get("invite_code", "").upper():
                return 403, {"error": "This group is private. Please enter a valid invite code."}

        group["members"].append(
            {
                "user_id": user["id"],
                "display_name": user["display_name"],
                "role": "member",
                "joined_at": _utc_iso(now),
            }
        )
        self.store.write(state)
        return 200, {"group": group, "message": f"Joined '{group['name']}'."}

    def leave_group(self, group_id: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))
        group = next((g for g in state["groups"] if g["id"] == group_id), None)
        if not group:
            return 404, {"error": "Study group not found."}

        before = len(group.get("members", []))
        group["members"] = [m for m in group.get("members", []) if m["user_id"] != user["id"]]
        if len(group["members"]) == before:
            return 400, {"error": "You are not a member of this group."}

        self.store.write(state)
        return 200, {"group": group, "message": f"Left '{group['name']}'."}

    def create_task(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        user = self._get_user(state, payload.get("user_id"))
        title = str(payload.get("title", "")).strip()
        priority = str(payload.get("priority", "Medium")).strip().capitalize()
        deadline_raw = str(payload.get("deadline", "")).strip()
        course_id = str(payload.get("course_id", "")).strip()
        reminder_enabled = bool(payload.get("reminder_enabled", True))
        try:
            lead_min = int(payload.get("reminder_minutes_before", 60))
        except (TypeError, ValueError):
            lead_min = 60

        if not title:
            return 400, {"error": "Task title is required."}
        if priority not in ("High", "Medium", "Low"):
            return 400, {"error": "Priority must be High, Medium, or Low."}
        if not deadline_raw:
            return 400, {"error": "A valid task deadline is required."}
        try:
            deadline_dt = parse_iso(deadline_raw)
        except ValueError:
            return 400, {"error": "Invalid deadline date/time format."}

        task = {
            "id": f"tsk-{uuid.uuid4().hex[:8]}",
            "user_id": user["id"],
            "course_id": course_id,
            "title": title,
            "priority": priority,
            "deadline": _utc_iso(deadline_dt),
            "status": "pending",
            "reminder_enabled": reminder_enabled,
            "reminder_minutes_before": max(5, lead_min),
            "created_at": _utc_iso(),
        }
        state["tasks"].append(task)
        self.store.write(state)
        return 201, {"task": task, "message": "Study task added."}

    def update_task(self, task_id: str, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        task = next((t for t in state["tasks"] if t["id"] == task_id), None)
        if not task:
            return 404, {"error": "Task not found."}

        if "title" in payload:
            title = str(payload["title"]).strip()
            if not title:
                return 400, {"error": "Task title cannot be empty."}
            task["title"] = title
        if "priority" in payload:
            prio = str(payload["priority"]).strip().capitalize()
            if prio not in ("High", "Medium", "Low"):
                return 400, {"error": "Priority must be High, Medium, or Low."}
            task["priority"] = prio
        if "deadline" in payload:
            try:
                dt = parse_iso(str(payload["deadline"]))
            except ValueError:
                return 400, {"error": "Invalid deadline format."}
            task["deadline"] = _utc_iso(dt)
        if "status" in payload:
            st = str(payload["status"]).strip().lower()
            if st not in ("pending", "completed"):
                return 400, {"error": "Status must be 'pending' or 'completed'."}
            task["status"] = st
        if "reminder_enabled" in payload:
            task["reminder_enabled"] = bool(payload["reminder_enabled"])
        if "course_id" in payload:
            task["course_id"] = str(payload["course_id"]).strip()

        self.store.write(state)
        return 200, {"task": task, "message": "Task updated."}

    def delete_task(self, task_id: str) -> Tuple[int, Dict[str, Any]]:
        state = self.store.read()
        before = len(state["tasks"])
        state["tasks"] = [t for t in state["tasks"] if t["id"] != task_id]
        if len(state["tasks"]) == before:
            return 404, {"error": "Task not found."}
        self.store.write(state)
        return 200, {"deleted": True, "message": "Task deleted."}

    def dismiss_reminder(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        dedup_key = str(payload.get("dedup_key", "")).strip()
        if not dedup_key:
            return 400, {"error": "dedup_key is required."}
        state = self.store.read()
        delivered = state.setdefault("delivered_reminders", [])
        if dedup_key not in delivered:
            delivered.append(dedup_key)
            self.store.write(state)
        return 200, {"dismissed": True}


def create_handler(app: StudyTrackerApp):
    """Create a BaseHTTPRequestHandler subclass bound to the StudyTrackerApp instance."""

    class RequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            if os.environ.get("SILENT_HTTP_LOGS") == "1":
                return
            super().log_message(format, *args)

        def _get_bearer_token(self) -> Optional[str]:
            auth = self.headers.get("Authorization", "")
            return auth[7:].strip() if auth.startswith("Bearer ") else None

        def _require_auth_uid(self) -> Optional[str]:
            uid = app.resolve_token_user_id(self._get_bearer_token())
            if not uid:
                self._send_json(401, {"error": "Please sign in to access your study account."})
                return None
            return uid

        def _send_json(self, status: int, data: Dict[str, Any]) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, filepath: str) -> None:
            if not os.path.isfile(filepath):
                self._send_json(404, {"error": "File not found."})
                return
            mime, _ = mimetypes.guess_type(filepath)
            content_type = mime or "application/octet-stream"
            if content_type.startswith("text/") or content_type == "application/javascript":
                content_type += "; charset=utf-8"
            with open(filepath, "rb") as fh:
                content = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def _read_json_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
                return parsed if isinstance(parsed, dict) else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ValueError("Invalid JSON request body.")

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/" or path == "/index.html":
                self._send_file(os.path.join(TEMPLATES_DIR, "index.html")) if os.path.isfile(os.path.join(TEMPLATES_DIR, "index.html")) else self._send_json(200, {"app": "FocusLedger"})
                return

            if path.startswith("/static/"):
                rel = os.path.normpath(path[len("/static/"):]).lstrip(os.sep)
                full = os.path.abspath(os.path.join(STATIC_DIR, rel))
                if not full.startswith(os.path.abspath(STATIC_DIR)):
                    self._send_json(403, {"error": "Forbidden."})
                    return
                self._send_file(full) if os.path.isfile(full) else self._send_json(200, {})
                return

            if path == "/api/health":
                self._send_json(200, {"status": "ok", "storage": "json-file", "database": "none"})
                return

            if path == "/api/bootstrap":
                auth_uid = self._require_auth_uid()
                if not auth_uid:
                    return
                target_date = qs.get("date", [None])[0]
                week_ref = qs.get("week_ref", [None])[0]
                data = app.get_bootstrap(user_id=auth_uid, target_date=target_date, week_ref=week_ref)
                self._send_json(200, data)
                return

            if path == "/api/export":
                if not self._require_auth_uid():
                    return
                self._send_json(200, app.store.export_data())
                return

            if path == "/api/sessions":
                auth_uid = self._require_auth_uid()
                if not auth_uid:
                    return
                state = app.store.read()
                user_id = auth_uid
                course_id = qs.get("course_id", [None])[0]
                status_filter = qs.get("status", [None])[0]
                date_filter = qs.get("date", [None])[0]
                items = state["sessions"]
                if user_id:
                    items = [s for s in items if s.get("user_id") == user_id]
                if course_id:
                    items = [s for s in items if s.get("course_id") == course_id]
                if status_filter:
                    items = [s for s in items if s.get("status") == status_filter]
                if date_filter:
                    items = [s for s in items if s.get("credited_date") == date_filter]
                items = sorted(items, key=lambda s: s.get("started_at", ""), reverse=True)
                self._send_json(200, {"sessions": items})
                return

            self._send_json(404, {"error": f"Endpoint not found: {path}"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json_body()
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return

            if path == "/api/auth/register":
                code, resp = app.register_user(body)
                self._send_json(code, resp)
                return

            if path == "/api/auth/login":
                code, resp = app.login_user(body)
                self._send_json(code, resp)
                return

            if path == "/api/auth/logout":
                code, resp = app.logout_user(self._get_bearer_token())
                self._send_json(code, resp)
                return

            if path == "/api/reset-demo":
                app.store.reset_demo()
                self._send_json(200, {"message": "Demo dataset restored. Please sign in again."})
                return

            auth_uid = self._require_auth_uid()
            if not auth_uid:
                return
            body["user_id"] = auth_uid

            if path == "/api/courses":
                code, resp = app.create_course(body)
                self._send_json(code, resp)
                return

            if path == "/api/sessions/start":
                code, resp = app.start_session(body)
                self._send_json(code, resp)
                return

            m_comp = re.fullmatch(r"/api/sessions/([^/]+)/complete", path)
            if m_comp:
                code, resp = app.complete_session(m_comp.group(1), body)
                self._send_json(code, resp)
                return

            m_int = re.fullmatch(r"/api/sessions/([^/]+)/interrupt", path)
            if m_int:
                code, resp = app.interrupt_session(m_int.group(1))
                self._send_json(code, resp)
                return

            m_note = re.fullmatch(r"/api/sessions/([^/]+)/notes", path)
            if m_note:
                code, resp = app.add_distraction_note(m_note.group(1), body)
                self._send_json(code, resp)
                return

            if path == "/api/groups":
                code, resp = app.create_group(body)
                self._send_json(code, resp)
                return

            m_join = re.fullmatch(r"/api/groups/([^/]+)/join", path)
            if m_join:
                code, resp = app.join_group(m_join.group(1), body)
                self._send_json(code, resp)
                return

            m_leave = re.fullmatch(r"/api/groups/([^/]+)/leave", path)
            if m_leave:
                code, resp = app.leave_group(m_leave.group(1), body)
                self._send_json(code, resp)
                return

            if path == "/api/tasks":
                code, resp = app.create_task(body)
                self._send_json(code, resp)
                return

            if path == "/api/reminders/dismiss":
                code, resp = app.dismiss_reminder(body)
                self._send_json(code, resp)
                return

            if path == "/api/reset-demo":
                app.store.reset_demo()
                self._send_json(200, {"message": "Demo dataset restored."})
                return

            if path == "/api/import":
                try:
                    app.store.import_data(body)
                except ValueError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                self._send_json(200, {"message": "Study data backup imported successfully."})
                return

            self._send_json(404, {"error": f"Endpoint not found: {path}"})

        def do_PATCH(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json_body()
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return

            auth_uid = self._require_auth_uid()
            if not auth_uid:
                return
            body["user_id"] = auth_uid

            if path == "/api/profile":
                code, resp = app.update_profile(body)
                self._send_json(code, resp)
                return

            if not self._require_auth_uid():
                return

            m_crs = re.fullmatch(r"/api/courses/([^/]+)", path)
            if m_crs:
                code, resp = app.update_course(m_crs.group(1), body)
                self._send_json(code, resp)
                return

            m_tsk = re.fullmatch(r"/api/tasks/([^/]+)", path)
            if m_tsk:
                code, resp = app.update_task(m_tsk.group(1), body)
                self._send_json(code, resp)
                return

            self._send_json(404, {"error": f"Endpoint not found: {path}"})

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path

            m_crs = re.fullmatch(r"/api/courses/([^/]+)", path)
            if m_crs:
                code, resp = app.delete_course(m_crs.group(1))
                self._send_json(code, resp)
                return

            m_tsk = re.fullmatch(r"/api/tasks/([^/]+)", path)
            if m_tsk:
                code, resp = app.delete_task(m_tsk.group(1))
                self._send_json(code, resp)
                return

            self._send_json(404, {"error": f"Endpoint not found: {path}"})

    return RequestHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    data_path: Optional[str] = None,
    seed_on_init: bool = True,
) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance."""
    store_path = data_path or os.environ.get(
        "STUDY_TRACKER_DATA", os.path.join(os.getcwd(), "data", "store.json")
    )
    store = JsonStore(store_path, seed_on_init=seed_on_init)
    app = StudyTrackerApp(store)
    handler_cls = create_handler(app)
    return ThreadingHTTPServer((host, port), handler_cls)


def run_server() -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8000"))
    server = create_server(host=host, port=port)
    print(f"Study Streak & Pomodoro Tracker running at http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
