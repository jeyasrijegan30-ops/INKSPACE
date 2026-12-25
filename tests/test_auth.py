import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.user import User
from config import Config


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")

        class TestConfig(Config):
            TESTING = True
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{self.db_path}"

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.engine.dispose()
        os.close(self.db_fd)
        os.unlink(self.db_path)

    def test_register_success_and_db_record(self):
        resp = self.client.post(
            "/register",
            data={
                "username": "Alice",
                "email": "alice@example.com",
                "password": "password123",
                "confirm_password": "password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Registration successful! Please log in.", resp.data)

        with self.app.app_context():
            user = User.query.filter_by(email="alice@example.com").first()
            self.assertIsNotNone(user)
            self.assertEqual(user.username, "Alice")
            self.assertNotEqual(user.password_hash, "password123")
            self.assertTrue(user.check_password("password123"))

    def test_duplicate_email_rejected(self):
        self.client.post(
            "/register",
            data={
                "username": "Alice",
                "email": "alice@example.com",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        resp = self.client.post(
            "/register",
            data={
                "username": "Alice2",
                "email": "alice@example.com",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn(b"An account with this email already exists.", resp.data)

    def test_login_and_logout(self):
        self.client.post(
            "/register",
            data={
                "username": "Bob",
                "email": "bob@example.com",
                "password": "secret123",
                "confirm_password": "secret123",
            },
        )

        # Incorrect password
        bad_resp = self.client.post(
            "/login",
            data={"email": "bob@example.com", "password": "wrongpassword"},
        )
        self.assertEqual(bad_resp.status_code, 401)
        self.assertIn(b"Invalid email or password.", bad_resp.data)

        # Correct login
        login_resp = self.client.post(
            "/login",
            data={"email": "bob@example.com", "password": "secret123"},
            follow_redirects=True,
        )
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b"Logout", login_resp.data)
        self.assertIn(b"Bob", login_resp.data)

        # Logout
        logout_resp = self.client.post("/logout", follow_redirects=True)
        self.assertEqual(logout_resp.status_code, 200)
        self.assertIn(b"You have been logged out.", logout_resp.data)
        self.assertNotIn(b"Logout", logout_resp.data)

    def test_profile_page_requires_login_and_shows_user_info(self):
        # Unauthenticated -> redirect to login
        anon_resp = self.client.get("/profile", follow_redirects=False)
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn("/login", anon_resp.headers["Location"])

        # Register, login, and view profile
        self.client.post(
            "/register",
            data={
                "username": "Diana",
                "email": "diana@example.com",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        self.client.post("/login", data={"email": "diana@example.com", "password": "password123"})
        prof_resp = self.client.get("/profile")
        self.assertEqual(prof_resp.status_code, 200)
        self.assertIn(b"Diana", prof_resp.data)
        self.assertIn(b"diana@example.com", prof_resp.data)


if __name__ == "__main__":
    unittest.main()
