import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.contact_message import ContactMessage
from config import Config


class FooterPagesTestCase(unittest.TestCase):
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

    def test_footer_links_and_no_not_configured_text(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertNotIn(b"Not configured", home.data)

        for path in ("/about", "/privacy", "/terms", "/contact"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200)

    def test_contact_form_validation_and_persistence(self):
        bad = self.client.post(
            "/contact",
            data={"name": "Alice", "email": "not-an-email", "subject": "Hi", "message": "Hello"},
        )
        self.assertEqual(bad.status_code, 400)

        good = self.client.post(
            "/contact",
            data={
                "name": "Alice",
                "email": "alice@example.com",
                "subject": "Feedback",
                "message": "Love the editorial design!",
            },
            follow_redirects=True,
        )
        self.assertEqual(good.status_code, 200)
        self.assertIn(b"Thank you! Your message has been received.", good.data)

        with self.app.app_context():
            msg = ContactMessage.query.first()
            self.assertIsNotNone(msg)
            self.assertEqual(msg.email, "alice@example.com")


if __name__ == "__main__":
    unittest.main()

    def test_quick_links_sections_and_write_story_redirect(self):
        home = self.client.get("/")
        self.assertIn(b'id="categories"', home.data)
        self.assertIn(b'id="latest"', home.data)

        # Unauthenticated Write a Story -> redirects to /login?next=/posts/create
        anon = self.client.get("/posts/create", follow_redirects=False)
        self.assertEqual(anon.status_code, 302)
        self.assertIn("/login?next=/posts/create", anon.headers["Location"])

        # Register and login with next=/posts/create -> redirects back to /posts/create
        self.client.post(
            "/register",
            data={
                "username": "Alice",
                "email": "alice@example.com",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        login_resp = self.client.post(
            "/login?next=/posts/create",
            data={"email": "alice@example.com", "password": "password123"},
            follow_redirects=False,
        )
        self.assertEqual(login_resp.status_code, 302)
        self.assertTrue(login_resp.headers["Location"].endswith("/posts/create"))
