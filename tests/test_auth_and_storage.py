"""Unit tests for PBKDF2 password hashing and atomic JSON storage (NO database)."""

import os
import tempfile
import unittest

from src.storage.json_store import JsonStore, build_default_state, hash_password, verify_password


class TestAuthAndStorage(unittest.TestCase):
    def test_password_hashing_and_verification(self):
        salt, pw_hash = hash_password("mySecurePass123")
        self.assertEqual(len(salt), 32)
        self.assertTrue(verify_password("mySecurePass123", salt, pw_hash))
        self.assertFalse(verify_password("wrongPassword", salt, pw_hash))
        self.assertFalse(verify_password("", salt, pw_hash))
        self.assertFalse(verify_password("mySecurePass123", "", pw_hash))

        # Different calls without salt produce distinct salts
        salt2, _ = hash_password("mySecurePass123")
        self.assertNotEqual(salt, salt2)

    def test_default_state_seeds_three_demo_users_with_valid_passwords(self):
        state = build_default_state()
        self.assertEqual(len(state["users"]), 3)
        self.assertIn("auth_tokens", state)
        for user in state["users"]:
            self.assertIn("password_salt", user)
            self.assertIn("password_hash", user)
            self.assertTrue(verify_password("study123", user["password_salt"], user["password_hash"]))

    def test_json_store_atomic_read_write_export_import_and_reset(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "store.json")
            store = JsonStore(path, seed_on_init=True)
            self.assertTrue(os.path.isfile(path))

            data = store.read()
            self.assertEqual(len(data["users"]), 3)

            # Mutate and write atomically
            data["tasks"].append({"id": "t-extra", "user_id": "student-1", "title": "Atomic write test"})
            store.write(data)
            reloaded = store.read()
            self.assertTrue(any(t["id"] == "t-extra" for t in reloaded["tasks"]))

            # Export and re-import
            exported = store.export_data()
            self.assertEqual(len(exported["users"]), 3)
            store.import_data(exported)

            # Invalid backup raises ValueError
            with self.assertRaises(ValueError):
                store.import_data({"users": []})

            # Reset demo restores clean 3-task seed
            fresh = store.reset_demo()
            self.assertFalse(any(t["id"] == "t-extra" for t in fresh["tasks"]))

    def test_empty_store_initialization(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "empty.json")
            store = JsonStore(path, seed_on_init=False)
            data = store.read()
            self.assertEqual(len(data["courses"]), 0)
            self.assertEqual(len(data["sessions"]), 0)


if __name__ == "__main__":
    unittest.main()
