import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from config import Config


class SecurityAuditTestCase(unittest.TestCase):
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

    def _register_and_login(self, username, email, password="password123"):
        self.client.post(
            "/register",
            data={
                "username": username,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
        )
        self.client.post("/login", data={"email": email, "password": password})

    def test_xss_escaping_and_unsafe_image_url_rejected(self):
        self._register_and_login("Alice", "alice@example.com")

        # Unsafe javascript: image_url rejected on web and API
        bad_web = self.client.post(
            "/posts/create",
            data={
                "title": "Test",
                "category": "Technology",
                "image_url": "javascript:alert(1)",
                "content": "Body",
            },
        )
        self.assertEqual(bad_web.status_code, 400)

        bad_api = self.client.post(
            "/api/posts",
            json={
                "title": "Test",
                "category": "Technology",
                "image_url": "javascript:alert(1)",
                "content": "Body",
            },
        )
        self.assertEqual(bad_api.status_code, 400)

        # Script tags in title/content are escaped in HTML
        self.client.post(
            "/posts/create",
            data={
                "title": "<script>alert(1)</script>",
                "category": "Technology",
                "content": "<img src=x onerror=alert(1)>",
                "action": "publish",
            },
        )
        home = self.client.get("/")
        self.assertNotIn(b"<script>alert(1)</script>", home.data)
        self.assertIn(b"&lt;script&gt;alert(1)&lt;/script&gt;", home.data)

    def test_session_cookie_security_flags(self):
        self.assertTrue(self.app.config.get("SESSION_COOKIE_HTTPONLY"))
        self.assertEqual(self.app.config.get("SESSION_COOKIE_SAMESITE"), "Lax")


if __name__ == "__main__":
    unittest.main()
