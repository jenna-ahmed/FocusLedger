"""Live HTTP Integration Tests covering Authentication & all 20 User Stories."""

import json
import os
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.server import create_server


class TestAPIIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["SILENT_HTTP_LOGS"] = "1"
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.data_path = os.path.join(cls.tmpdir.name, "test_store.json")
        cls.server = create_server(host="127.0.0.1", port=0, data_path=cls.data_path, seed_on_init=True)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

        # Authenticate seeded demo accounts to obtain Bearer tokens
        cls.tokens = {}
        for username in ("nour", "youssef", "salma"):
            st, body = cls._raw_request("POST", "/api/auth/login", {"username": username, "password": "study123"})
            assert st == 200, f"Demo login failed for {username}: {body}"
            cls.tokens[username] = body["token"]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmpdir.cleanup()

    @classmethod
    def _raw_request(cls, method: str, path: str, payload=None, token: str = None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = Request(f"{cls.base_url}{path}", data=data, method=method, headers=headers)
        try:
            with urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def request_json(self, method: str, path: str, payload=None, user: str = "nour"):
        token = self.tokens[user] if user else None
        return self._raw_request(method, path, payload=payload, token=token)

    def test_01_health_assets_and_auth_lifecycle(self):
        # Health endpoint is public and confirms zero-database architecture
        status, body = self.request_json("GET", "/api/health", user=None)
        self.assertEqual(status, 200)
        self.assertEqual(body["database"], "none")

        # Protected endpoint rejects unauthenticated requests with 401
        status, _ = self.request_json("GET", "/api/bootstrap", user=None)
        self.assertEqual(status, 401)

        # Static HTML/CSS/JS assets serve cleanly
        with urlopen(f"{self.base_url}/") as resp:
            html = resp.read().decode("utf-8")
            self.assertEqual(resp.status, 200)
            self.assertIn("FocusLedger", html)
        with urlopen(f"{self.base_url}/static/css/styles.css") as resp:
            self.assertEqual(resp.status, 200)
        with urlopen(f"{self.base_url}/static/js/app.js") as resp:
            self.assertEqual(resp.status, 200)

        # Register a new personal account, verify login & logout
        st, reg = self._raw_request(
            "POST",
            "/api/auth/register",
            {"display_name": "Omar Tarek", "username": "omartarek", "password": "secure99"},
        )
        self.assertEqual(st, 201)
        self.assertIn("token", reg)
        self.assertNotIn("password_hash", reg["user"])

        # Duplicate username rejected with 409
        st, _ = self._raw_request(
            "POST",
            "/api/auth/register",
            {"display_name": "Omar Duplicate", "username": "omartarek", "password": "secure99"},
        )
        self.assertEqual(st, 409)

        # Wrong password rejected with 401
        st, _ = self._raw_request("POST", "/api/auth/login", {"username": "omartarek", "password": "wrong"})
        self.assertEqual(st, 401)

        # Logout invalidates token
        st, _ = self._raw_request("POST", "/api/auth/logout", token=reg["token"])
        self.assertEqual(st, 200)
        st, _ = self._raw_request("GET", "/api/bootstrap", token=reg["token"])
        self.assertEqual(st, 401)

    def test_02_courses_crud_validation_duplicate_and_archive(self):
        # Missing fields -> 400
        st, body = self.request_json("POST", "/api/courses", {"code": "", "name": ""})
        self.assertEqual(st, 400)
        self.assertIn("fields", body)

        # Create valid course -> 201
        st, body = self.request_json(
            "POST",
            "/api/courses",
            {"code": "SE 401", "name": "Software Architecture"},
        )
        self.assertEqual(st, 201)
        cid = body["course"]["id"]

        # Duplicate code -> 409
        st, _ = self.request_json(
            "POST",
            "/api/courses",
            {"code": "se 401", "name": "Duplicate"},
        )
        self.assertEqual(st, 409)

        # Edit course -> 200
        st, body = self.request_json("PATCH", f"/api/courses/{cid}", {"name": "Software Architecture & Design"})
        self.assertEqual(st, 200)
        self.assertEqual(body["course"]["name"], "Software Architecture & Design")

        # Delete course with no sessions -> permanently removed
        st, body = self.request_json("DELETE", f"/api/courses/{cid}")
        self.assertEqual(st, 200)
        self.assertTrue(body.get("deleted"))

        # Delete course WITH existing sessions -> archived to preserve history
        st, body = self.request_json("DELETE", "/api/courses/crs-set312")
        self.assertEqual(st, 200)
        self.assertTrue(body.get("archived"))

        # Restore it for subsequent tests
        st, _ = self.request_json("PATCH", "/api/courses/crs-set312", {"archived": False})
        self.assertEqual(st, 200)

    def test_03_pomodoro_start_notes_interrupt_complete_and_break(self):
        # Starting without course -> 400
        st, _ = self.request_json("POST", "/api/sessions/start", {"type": "focus"})
        self.assertEqual(st, 400)

        # Start focus session -> 201
        st, body = self.request_json(
            "POST",
            "/api/sessions/start",
            {"type": "focus", "course_id": "crs-set312"},
        )
        self.assertEqual(st, 201)
        sid = body["session"]["id"]

        # Add empty distraction note -> 400
        st, _ = self.request_json("POST", f"/api/sessions/{sid}/notes", {"text": "   "})
        self.assertEqual(st, 400)

        # Add valid distraction note -> 201
        st, body = self.request_json("POST", f"/api/sessions/{sid}/notes", {"text": "Checked Discord ping"})
        self.assertEqual(st, 201)

        # Interrupt session -> 200 (0 minutes credited)
        st, body = self.request_json("POST", f"/api/sessions/{sid}/interrupt")
        self.assertEqual(st, 200)
        self.assertEqual(body["session"]["status"], "Interrupted")

        # Interrupting again -> 400
        st, _ = self.request_json("POST", f"/api/sessions/{sid}/interrupt")
        self.assertEqual(st, 400)

        # Start & complete a focus session (advances nour today from 1/2 to 2/2 -> streak 3)
        st, body = self.request_json(
            "POST",
            "/api/sessions/start",
            {"type": "focus", "course_id": "crs-set312"},
        )
        self.assertEqual(st, 201)
        sid2 = body["session"]["id"]

        st, body = self.request_json(
            "POST", f"/api/sessions/{sid2}/complete", {"demo_fast_forward": True}
        )
        self.assertEqual(st, 200)
        self.assertEqual(body["session"]["status"], "Completed")

        # Verify streak advanced to 3
        st, boot = self.request_json("GET", "/api/bootstrap")
        self.assertEqual(st, 200)
        self.assertEqual(boot["streak"]["current_streak"], 3)
        self.assertTrue(boot["streak"]["today_goal_met"])

        # Start & complete a 5-minute break (SSPT-18)
        st, body = self.request_json("POST", "/api/sessions/start", {"type": "break"})
        self.assertEqual(st, 201)
        self.assertEqual(body["session"]["duration_minutes"], 5)
        st, _ = self.request_json(
            "POST", f"/api/sessions/{body['session']['id']}/complete", {"demo_fast_forward": True}
        )
        self.assertEqual(st, 200)

    def test_04_study_groups_join_private_duplicate_and_leave(self):
        # Create private group with max_members=2 as nour
        st, body = self.request_json(
            "POST",
            "/api/groups",
            {
                "name": "Test Private Crew",
                "is_private": True,
                "invite_code": "SECRET7",
                "max_members": 2,
                "weekly_goal_minutes": 200,
            },
            user="nour",
        )
        self.assertEqual(st, 201)
        gid = body["group"]["id"]

        # Duplicate join by owner -> 409
        st, _ = self.request_json("POST", f"/api/groups/{gid}/join", {"invite_code": "SECRET7"}, user="nour")
        self.assertEqual(st, 409)

        # Wrong invite code -> 403
        st, _ = self.request_json("POST", f"/api/groups/{gid}/join", {"invite_code": "WRONG"}, user="youssef")
        self.assertEqual(st, 403)

        # Valid invite code -> 200
        st, _ = self.request_json("POST", f"/api/groups/{gid}/join", {"invite_code": "SECRET7"}, user="youssef")
        self.assertEqual(st, 200)

        # Group now full (2/2) -> salma denied with 403
        st, _ = self.request_json("POST", f"/api/groups/{gid}/join", {"invite_code": "SECRET7"}, user="salma")
        self.assertEqual(st, 403)

        # Leave group -> 200
        st, _ = self.request_json("POST", f"/api/groups/{gid}/leave", {}, user="youssef")
        self.assertEqual(st, 200)

    def test_05_tasks_reminders_profile_sessions_and_backup(self):
        # Update daily goal & timezone (SSPT-17)
        st, _ = self.request_json("PATCH", "/api/profile", {"timezone": "Invalid/Zone"})
        self.assertEqual(st, 400)
        st, _ = self.request_json(
            "PATCH", "/api/profile", {"daily_goal_sessions": 2, "timezone": "Africa/Cairo"}
        )
        self.assertEqual(st, 200)

        # Create, complete, delete task (SSPT-14)
        st, body = self.request_json(
            "POST",
            "/api/tasks",
            {
                "title": "Prepare live demo",
                "priority": "High",
                "deadline": "2026-12-10T18:00:00Z",
            },
        )
        self.assertEqual(st, 201)
        tid = body["task"]["id"]
        st, _ = self.request_json("PATCH", f"/api/tasks/{tid}", {"status": "completed"})
        self.assertEqual(st, 200)
        st, _ = self.request_json("DELETE", f"/api/tasks/{tid}")
        self.assertEqual(st, 200)

        # Filter session history (SSPT-21)
        st, sess = self.request_json("GET", "/api/sessions?status=Completed")
        self.assertEqual(st, 200)
        self.assertTrue(all(s["status"] == "Completed" for s in sess["sessions"]))

        # Dismiss reminder (SSPT-16)
        st, _ = self.request_json("POST", "/api/reminders/dismiss", {"dedup_key": "tsk-1:test"})
        self.assertEqual(st, 200)

        # Export & import backup (SSPT-22)
        st, backup = self.request_json("GET", "/api/export")
        self.assertEqual(st, 200)
        st, _ = self.request_json("POST", "/api/import", backup)
        self.assertEqual(st, 200)


if __name__ == "__main__":
    unittest.main()
