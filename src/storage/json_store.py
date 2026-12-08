"""Lightweight JSON file persistence store (NO database / NO SQL).

Provides thread-safe, atomic JSON persistence for application state, seeded with
realistic synthetic test data on first run so the application is immediately
demonstrable while respecting academic ground rules (no real personal data).
"""

from __future__ import annotations

import copy
import json
import os
import hashlib
import hmac
import secrets
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from src.domain.rules import FOCUS_DURATION_MINUTES, to_local_date_str


def hash_password(password: str, salt_hex: Optional[str] = None) -> tuple[str, str]:
    salt = salt_hex or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), 100_000)
    return salt, dk.hex()


def verify_password(password: str, salt_hex: str, expected_hash: str) -> bool:
    if not password or not salt_hex or not expected_hash:
        return False
    _, computed = hash_password(password, salt_hex)
    return hmac.compare_digest(computed, expected_hash)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_default_state(now: Optional[datetime] = None) -> Dict[str, Any]:
    """Create a realistic synthetic initial dataset for first-time launch."""
    ref = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    tz_name = "Africa/Cairo"

    # Helper for past days at 14:00 UTC (16:00 Cairo)
    def day_at(days_ago: int, hour: int = 14, minute: int = 0) -> datetime:
        base = (ref - timedelta(days=days_ago)).replace(
            hour=hour, minute=minute, second=0, microsecond=0
        )
        return base

    demo_salt, demo_hash = hash_password("study123")

    users = [
        {
            "id": "student-1",
            "username": "nour",
            "display_name": "Nour Ahmed",
            "role": "Student",
            "daily_goal_sessions": 2,
            "timezone": tz_name,
            "reminders_enabled": True,
            "password_salt": demo_salt,
            "password_hash": demo_hash,
        },
        {
            "id": "student-2",
            "username": "youssef",
            "display_name": "Youssef Hassan",
            "role": "Study-group member",
            "daily_goal_sessions": 2,
            "timezone": tz_name,
            "reminders_enabled": True,
            "password_salt": demo_salt,
            "password_hash": demo_hash,
        },
        {
            "id": "student-3",
            "username": "salma",
            "display_name": "Salma Khaled",
            "role": "Study-group member",
            "daily_goal_sessions": 3,
            "timezone": tz_name,
            "reminders_enabled": True,
            "password_salt": demo_salt,
            "password_hash": demo_hash,
        },
    ]

    courses = [
        {
            "id": "crs-set312",
            "user_id": "student-1",
            "code": "SET 312",
            "name": "Agile Software Engineering",
            "color": "#0F5C4D",
            "archived": False,
            "created_at": _iso(day_at(10, 9)),
        },
        {
            "id": "crs-cs301",
            "user_id": "student-1",
            "code": "CS 301",
            "name": "Algorithms & Complexity",
            "color": "#1D4ED8",
            "archived": False,
            "created_at": _iso(day_at(10, 9, 10)),
        },
        {
            "id": "crs-cs308",
            "user_id": "student-1",
            "code": "CS 308",
            "name": "Computer Networks",
            "color": "#B45309",
            "archived": False,
            "created_at": _iso(day_at(9, 10)),
        },
        {
            "id": "crs-set312-u2",
            "user_id": "student-2",
            "code": "SET 312",
            "name": "Agile Software Engineering",
            "color": "#0F5C4D",
            "archived": False,
            "created_at": _iso(day_at(8, 10)),
        },
        {
            "id": "crs-cs301-u3",
            "user_id": "student-3",
            "code": "CS 301",
            "name": "Algorithms & Complexity",
            "color": "#1D4ED8",
            "archived": False,
            "created_at": _iso(day_at(8, 10)),
        },
    ]

    # Build a 2-day existing streak for student-1 (2 days ago + yesterday), plus 1 session today
    sessions = []
    seed_plan = [
        # (id, user_id, course_id, course_code, course_name, days_ago, hour, status, notes)
        ("ses-seed-1", "student-1", "crs-set312", "SET 312", "Agile Software Engineering", 2, 13, "Completed", []),
        ("ses-seed-2", "student-1", "crs-cs301", "CS 301", "Algorithms & Complexity", 2, 15, "Completed", []),
        (
            "ses-seed-3",
            "student-1",
            "crs-set312",
            "SET 312",
            "Agile Software Engineering",
            1,
            11,
            "Completed",
            [{"id": "note-1", "text": "Phone notification during sprint review reading", "created_at": _iso(day_at(1, 11, 12))}],
        ),
        ("ses-seed-4", "student-1", "crs-cs308", "CS 308", "Computer Networks", 1, 14, "Completed", []),
        ("ses-seed-5", "student-1", "crs-cs301", "CS 301", "Algorithms & Complexity", 1, 16, "Interrupted", []),
        ("ses-seed-6", "student-1", "crs-set312", "SET 312", "Agile Software Engineering", 0, 9, "Completed", []),
        # Peer group member sessions for weekly challenge
        ("ses-seed-7", "student-2", "crs-set312-u2", "SET 312", "Agile Software Engineering", 1, 12, "Completed", []),
        ("ses-seed-8", "student-2", "crs-set312-u2", "SET 312", "Agile Software Engineering", 0, 10, "Completed", []),
        ("ses-seed-9", "student-3", "crs-cs301-u3", "CS 301", "Algorithms & Complexity", 0, 11, "Completed", []),
    ]

    for sid, uid, cid, ccode, cname, d_ago, hr, status, notes in seed_plan:
        start_dt = day_at(d_ago, hr, 0)
        # Ensure today's seeded sessions are in the past relative to ref
        if d_ago == 0 and start_dt > ref - timedelta(minutes=30):
            start_dt = ref - timedelta(minutes=45)
        end_dt = start_dt + timedelta(minutes=FOCUS_DURATION_MINUTES if status == "Completed" else 9)
        sessions.append(
            {
                "id": sid,
                "user_id": uid,
                "course_id": cid,
                "course_code": ccode,
                "course_name": cname,
                "type": "focus",
                "duration_minutes": FOCUS_DURATION_MINUTES,
                "status": status,
                "started_at": _iso(start_dt),
                "ended_at": _iso(end_dt),
                "credited_date": to_local_date_str(start_dt, tz_name),
                "credited_timezone": tz_name,
                "distraction_notes": notes,
            }
        )

    groups = [
        {
            "id": "grp-agile-squad",
            "name": "SET 312 Agile Sprint Squad",
            "description": "Weekly 250-minute focus challenge for Agile Software Engineering labs and TDD prep.",
            "invite_code": "AGILE2026",
            "is_private": False,
            "max_members": 6,
            "weekly_goal_minutes": 250,
            "created_by": "student-1",
            "created_at": _iso(day_at(7, 8)),
            "members": [
                {
                    "user_id": "student-1",
                    "display_name": "Nour Ahmed",
                    "role": "owner",
                    "joined_at": _iso(day_at(7, 8)),
                },
                {
                    "user_id": "student-2",
                    "display_name": "Youssef Hassan",
                    "role": "member",
                    "joined_at": _iso(day_at(6, 9)),
                },
            ],
        },
        {
            "id": "grp-algo-lab",
            "name": "Algorithms Deep-Work Circle",
            "description": "Focused graph algorithms & dynamic programming revision group.",
            "invite_code": "ALGO99",
            "is_private": False,
            "max_members": 5,
            "weekly_goal_minutes": 300,
            "created_by": "student-3",
            "created_at": _iso(day_at(5, 8)),
            "members": [
                {
                    "user_id": "student-3",
                    "display_name": "Salma Khaled",
                    "role": "owner",
                    "joined_at": _iso(day_at(5, 8)),
                },
            ],
        },
        {
            "id": "grp-honors-private",
            "name": "Capstone Honors Study Room",
            "description": "Invite-only private study group (invite code: HONORS26).",
            "invite_code": "HONORS26",
            "is_private": True,
            "max_members": 4,
            "weekly_goal_minutes": 400,
            "created_by": "student-3",
            "created_at": _iso(day_at(4, 10)),
            "members": [
                {
                    "user_id": "student-3",
                    "display_name": "Salma Khaled",
                    "role": "owner",
                    "joined_at": _iso(day_at(4, 10)),
                },
            ],
        },
    ]

    tasks = [
        {
            "id": "tsk-1",
            "user_id": "student-1",
            "course_id": "crs-set312",
            "title": "Write Gherkin scenarios for streak midnight reset",
            "priority": "High",
            "deadline": _iso(ref + timedelta(minutes=45)),
            "status": "pending",
            "reminder_enabled": True,
            "reminder_minutes_before": 60,
            "created_at": _iso(day_at(1, 10)),
        },
        {
            "id": "tsk-2",
            "user_id": "student-1",
            "course_id": "crs-cs301",
            "title": "Solve 5 dynamic programming practice problems",
            "priority": "Medium",
            "deadline": _iso(ref + timedelta(days=2)),
            "status": "pending",
            "reminder_enabled": True,
            "reminder_minutes_before": 120,
            "created_at": _iso(day_at(1, 12)),
        },
        {
            "id": "tsk-3",
            "user_id": "student-1",
            "course_id": "crs-cs308",
            "title": "Summarize TCP congestion control lecture slides",
            "priority": "Low",
            "deadline": _iso(day_at(1, 18)),
            "status": "completed",
            "reminder_enabled": False,
            "reminder_minutes_before": 60,
            "created_at": _iso(day_at(3, 14)),
        },
    ]

    return {
        "schema_version": 1,
        "users": users,
        "courses": courses,
        "sessions": sessions,
        "groups": groups,
        "tasks": tasks,
        "auth_tokens": {},
        "delivered_reminders": [],
    }


class JsonStore:
    """Thread-safe, atomic JSON file storage backend (strictly no database)."""

    def __init__(self, filepath: str, seed_on_init: bool = True) -> None:
        self.filepath = filepath
        self._lock = threading.RLock()
        parent = os.path.dirname(os.path.abspath(filepath))
        if parent:
            os.makedirs(parent, exist_ok=True)
        if not os.path.exists(self.filepath):
            initial = build_default_state() if seed_on_init else self._empty_state()
            self._write_atomic(initial)

    @staticmethod
    def _empty_state() -> Dict[str, Any]:
        return {
            "schema_version": 1,
            "users": [
                {
                    "id": "student-1",
                    "display_name": "Nour Ahmed",
                    "role": "Student",
                    "daily_goal_sessions": 2,
                    "timezone": "Africa/Cairo",
                    "reminders_enabled": True,
                }
            ],
            "courses": [],
            "sessions": [],
            "groups": [],
            "tasks": [],
            "delivered_reminders": [],
        }

    def read(self) -> Dict[str, Any]:
        with self._lock:
            with open(self.filepath, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            data.setdefault("auth_tokens", {})
            return data

    def write(self, data: Dict[str, Any]) -> None:
        with self._lock:
            self._write_atomic(data)

    def _write_atomic(self, data: Dict[str, Any]) -> None:
        tmp_path = f"{self.filepath}.{uuid.uuid4().hex}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        os.replace(tmp_path, self.filepath)

    def reset_demo(self) -> Dict[str, Any]:
        with self._lock:
            fresh = build_default_state()
            self._write_atomic(fresh)
            return copy.deepcopy(fresh)

    def export_data(self) -> Dict[str, Any]:
        return copy.deepcopy(self.read())

    def import_data(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        required_keys = {"users", "courses", "sessions", "groups", "tasks"}
        if not isinstance(payload, dict) or not required_keys.issubset(payload.keys()):
            raise ValueError("Invalid backup format: missing required top-level keys.")
        sanitized = {
            "schema_version": int(payload.get("schema_version", 1)),
            "users": list(payload["users"]),
            "courses": list(payload["courses"]),
            "sessions": list(payload["sessions"]),
            "groups": list(payload["groups"]),
            "tasks": list(payload["tasks"]),
            "delivered_reminders": list(payload.get("delivered_reminders", [])),
        }
        if not sanitized["users"]:
            raise ValueError("Backup must include at least one user profile.")
        self.write(sanitized)
        return copy.deepcopy(sanitized)
