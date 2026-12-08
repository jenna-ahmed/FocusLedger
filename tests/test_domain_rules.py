"""TDD Unit Tests for Study Streak & Pomodoro Tracker Domain Rules.

Covers the professor's key rule, edge cases (midnight transitions, IANA time
zones, time-zone travel, interrupted sessions, idempotency), weekly group
challenges, gamification, and task reminders.
"""

import unittest
from datetime import datetime, timezone

from src.domain.rules import (
    compute_daily_focus_by_course,
    compute_gamification,
    compute_group_challenge,
    compute_remaining_seconds,
    compute_streak,
    compute_weekly_stats,
    evaluate_due_reminders,
    get_session_credited_date,
    is_eligible_completed_session,
    is_valid_timezone,
    to_local_date_str,
)


def make_session(
    sid: str,
    started_at: str,
    credited_date: str,
    status: str = "Completed",
    course_id: str = "crs-1",
    user_id: str = "student-1",
    session_type: str = "focus",
    duration_minutes: int = 25,
    tz_name: str = "Africa/Cairo",
):
    return {
        "id": sid,
        "user_id": user_id,
        "course_id": course_id,
        "course_code": "SET 312",
        "course_name": "Agile Software Engineering",
        "type": session_type,
        "duration_minutes": duration_minutes,
        "status": status,
        "started_at": started_at,
        "credited_date": credited_date,
        "credited_timezone": tz_name,
    }


class TestDomainRules(unittest.TestCase):
    def test_interrupted_and_break_sessions_are_not_eligible(self):
        completed = make_session("s1", "2026-12-03T10:00:00Z", "2026-12-03", status="Completed")
        interrupted = make_session("s2", "2026-12-03T11:00:00Z", "2026-12-03", status="Interrupted")
        running = make_session("s3", "2026-12-03T12:00:00Z", "2026-12-03", status="Running")
        break_ses = make_session(
            "s4",
            "2026-12-03T12:30:00Z",
            "2026-12-03",
            status="Completed",
            session_type="break",
            duration_minutes=5,
        )

        self.assertTrue(is_eligible_completed_session(completed))
        self.assertFalse(is_eligible_completed_session(interrupted))
        self.assertFalse(is_eligible_completed_session(running))
        self.assertFalse(is_eligible_completed_session(break_ses))

    def test_remaining_seconds_derived_from_persisted_timestamp(self):
        now = datetime(2026, 12, 3, 10, 10, 30, tzinfo=timezone.utc)
        rem = compute_remaining_seconds("2026-12-03T10:00:00Z", 25, now=now)
        self.assertEqual(rem, 14 * 60 + 30)

        expired = compute_remaining_seconds("2026-12-03T09:00:00Z", 25, now=now)
        self.assertEqual(expired, 0)

    def test_midnight_crossing_credits_session_to_start_local_date(self):
        # 21:50 UTC = 23:50 Africa/Cairo (UTC+2); finishes at 00:15 next day Cairo
        started = datetime(2026, 12, 3, 21, 50, 0, tzinfo=timezone.utc)
        credited = to_local_date_str(started, "Africa/Cairo")
        self.assertEqual(credited, "2026-12-03")

        ses = {
            "id": "mid-1",
            "started_at": "2026-12-03T21:50:00Z",
            "credited_timezone": "Africa/Cairo",
            "type": "focus",
            "status": "Completed",
            "duration_minutes": 25,
        }
        self.assertEqual(get_session_credited_date(ses), "2026-12-03")

    def test_daily_focus_per_course_excludes_interrupted_and_preserves_archived(self):
        courses = [
            {"id": "c1", "code": "SET 312", "name": "Agile SE", "color": "#0F5C4D", "archived": False},
            {"id": "c2", "code": "CS 301", "name": "Algorithms", "color": "#1D4ED8", "archived": True},
        ]
        sessions = [
            make_session("s1", "2026-12-03T08:00:00Z", "2026-12-03", course_id="c1"),
            make_session("s2", "2026-12-03T09:00:00Z", "2026-12-03", course_id="c1"),
            make_session("s3", "2026-12-03T10:00:00Z", "2026-12-03", course_id="c2"),
            make_session("s4", "2026-12-03T11:00:00Z", "2026-12-03", status="Interrupted", course_id="c2"),
        ]
        res = compute_daily_focus_by_course(sessions, courses, "2026-12-03", user_id="student-1")
        self.assertEqual(res["total_sessions"], 3)
        self.assertEqual(res["total_minutes"], 75)
        self.assertFalse(res["is_empty"])
        self.assertEqual(res["by_course"][0]["course_id"], "c1")
        self.assertEqual(res["by_course"][0]["minutes"], 50)
        self.assertEqual(res["by_course"][1]["course_id"], "c2")
        self.assertEqual(res["by_course"][1]["minutes"], 25)
        self.assertTrue(res["by_course"][1]["archived"])

    def test_streak_consecutive_days_and_ongoing_today_not_prematurely_reset(self):
        # Goal = 2 sessions/day. Dec 1 (2), Dec 2 (2), Dec 3 today (1 so far)
        sessions = [
            make_session("d1-1", "2026-12-01T10:00:00Z", "2026-12-01"),
            make_session("d1-2", "2026-12-01T11:00:00Z", "2026-12-01"),
            make_session("d2-1", "2026-12-02T10:00:00Z", "2026-12-02"),
            make_session("d2-2", "2026-12-02T11:00:00Z", "2026-12-02"),
            make_session("d3-1", "2026-12-03T10:00:00Z", "2026-12-03"),
        ]
        now = datetime(2026, 12, 3, 14, 0, tzinfo=timezone.utc)
        res = compute_streak(sessions, daily_goal_sessions=2, tz_name="Africa/Cairo", now=now)
        self.assertEqual(res["current_streak"], 2)
        self.assertFalse(res["today_goal_met"])
        self.assertEqual(res["remaining_sessions_today"], 1)

        # Complete second session today -> streak advances to 3
        sessions.append(make_session("d3-2", "2026-12-03T15:00:00Z", "2026-12-03"))
        res2 = compute_streak(sessions, daily_goal_sessions=2, tz_name="Africa/Cairo", now=now)
        self.assertEqual(res2["current_streak"], 3)
        self.assertTrue(res2["today_goal_met"])

    def test_streak_resets_to_zero_when_full_day_missed(self):
        # Dec 1 met, Dec 2 missed (only 1 completed + 1 interrupted), Dec 3 today (0)
        sessions = [
            make_session("d1-1", "2026-12-01T10:00:00Z", "2026-12-01"),
            make_session("d1-2", "2026-12-01T11:00:00Z", "2026-12-01"),
            make_session("d2-1", "2026-12-02T10:00:00Z", "2026-12-02"),
            make_session("d2-int", "2026-12-02T11:00:00Z", "2026-12-02", status="Interrupted"),
        ]
        now = datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc)
        res = compute_streak(sessions, daily_goal_sessions=2, tz_name="Africa/Cairo", now=now)
        self.assertEqual(res["current_streak"], 0)
        self.assertEqual(res["longest_streak"], 1)

    def test_timezone_change_does_not_duplicate_or_retroactively_award_day(self):
        # Sessions stored with their original credited_date in Africa/Cairo
        sessions = [
            make_session("tz-1", "2026-12-02T22:30:00Z", "2026-12-03", tz_name="Africa/Cairo"),
            make_session("tz-2", "2026-12-02T23:00:00Z", "2026-12-03", tz_name="Africa/Cairo"),
        ]
        # User switches timezone to America/New_York on 2026-12-03
        now = datetime(2026, 12, 3, 15, 0, tzinfo=timezone.utc)
        res = compute_streak(sessions, daily_goal_sessions=2, tz_name="America/New_York", now=now)
        self.assertEqual(res["total_qualifying_days"], 1)
        self.assertEqual(res["current_streak"], 1)

    def test_weekly_stats_and_empty_week(self):
        sessions = [
            make_session("w1", "2026-12-01T10:00:00Z", "2026-12-01"),
            make_session("w2", "2026-12-03T10:00:00Z", "2026-12-03"),
            make_session("w3", "2026-12-03T11:00:00Z", "2026-12-03", status="Interrupted"),
        ]
        res = compute_weekly_stats(sessions, tz_name="Africa/Cairo", reference_date="2026-12-03")
        self.assertEqual(res["week_start"], "2026-11-30")
        self.assertEqual(res["week_end"], "2026-12-06")
        self.assertEqual(res["total_minutes"], 50)
        self.assertFalse(res["is_empty"])

        empty_res = compute_weekly_stats(sessions, tz_name="Africa/Cairo", reference_date="2026-11-10")
        self.assertTrue(empty_res["is_empty"])
        self.assertEqual(empty_res["total_minutes"], 0)

    def test_group_challenge_idempotency_join_cutoff_and_interruption_exclusion(self):
        group = {
            "id": "g1",
            "name": "Sprint Squad",
            "weekly_goal_minutes": 100,
            "members": [
                {"user_id": "u1", "display_name": "Nour", "joined_at": "2026-11-30T08:00:00Z"},
                {"user_id": "u2", "display_name": "Youssef", "joined_at": "2026-12-02T12:00:00Z"},
            ],
        }
        s_u1 = make_session("s-u1-1", "2026-12-01T10:00:00Z", "2026-12-01", user_id="u1")
        s_u1_dup = dict(s_u1)  # Duplicate event
        s_u2_before_join = make_session("s-u2-early", "2026-12-01T10:00:00Z", "2026-12-01", user_id="u2")
        s_u2_after_join = make_session("s-u2-valid", "2026-12-02T14:00:00Z", "2026-12-02", user_id="u2")
        s_u2_interrupted = make_session(
            "s-u2-int", "2026-12-02T15:00:00Z", "2026-12-02", status="Interrupted", user_id="u2"
        )

        res = compute_group_challenge(
            group,
            [s_u1, s_u1_dup, s_u2_before_join, s_u2_after_join, s_u2_interrupted],
            tz_name="Africa/Cairo",
            reference_date="2026-12-03",
        )
        # Only s-u1-1 (25m) and s-u2-valid (25m) count => 50 min total
        self.assertEqual(res["total_sessions"], 2)
        self.assertEqual(res["total_minutes"], 50)
        self.assertEqual(res["progress_percent"], 50)

    def test_gamification_idempotent_and_zero_xp_for_interrupted(self):
        s1 = make_session("xp-1", "2026-12-03T10:00:00Z", "2026-12-03")
        s1_dup = dict(s1)
        s_int = make_session("xp-int", "2026-12-03T11:00:00Z", "2026-12-03", status="Interrupted")
        tasks = [{"id": "t1", "user_id": "student-1", "status": "completed"}]
        streak = {"longest_streak": 1, "total_qualifying_days": 1}

        gam = compute_gamification([s1, s1_dup, s_int], tasks, streak, user_id="student-1")
        # 1 session (50 XP) + 1 task (20 XP) + 2 badges unlocked (first_focus + goal_crusher = 200 XP) = 270 XP
        self.assertEqual(gam["completed_sessions"], 1)
        self.assertEqual(gam["total_xp"], 270)
        self.assertEqual(gam["level"], 2)

    def test_task_reminders_respect_status_toggle_and_dedup(self):
        now = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
        tasks = [
            {
                "id": "t-due",
                "title": "Submit Sprint 3 review",
                "priority": "High",
                "deadline": "2026-12-03T12:30:00Z",
                "status": "pending",
                "reminder_enabled": True,
                "reminder_minutes_before": 60,
            },
            {
                "id": "t-done",
                "title": "Completed task",
                "priority": "Medium",
                "deadline": "2026-12-03T12:30:00Z",
                "status": "completed",
                "reminder_enabled": True,
                "reminder_minutes_before": 60,
            },
            {
                "id": "t-muted",
                "title": "Muted task",
                "priority": "Low",
                "deadline": "2026-12-03T12:30:00Z",
                "status": "pending",
                "reminder_enabled": False,
                "reminder_minutes_before": 60,
            },
        ]
        due = evaluate_due_reminders(tasks, now=now)
        self.assertEqual(len(due), 1)
        self.assertEqual(due[0]["task_id"], "t-due")

        # After delivery/dismissal, duplicate reminder is prevented
        due_after = evaluate_due_reminders(tasks, now=now, delivered_keys=[due[0]["dedup_key"]])
        self.assertEqual(len(due_after), 0)

    def test_timezone_validation(self):
        self.assertTrue(is_valid_timezone("Africa/Cairo"))
        self.assertTrue(is_valid_timezone("UTC"))
        self.assertFalse(is_valid_timezone("Mars/Olympus"))


if __name__ == "__main__":
    unittest.main()
