import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.post import Post
from app.models.user import User
from config import Config
from seed import seed_data


class ProfileAndSeedTestCase(unittest.TestCase):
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

    def test_edit_profile_validation_and_search_reflection(self):
        # Unauthenticated user cannot access /profile/edit
        anon = self.client.get("/profile/edit", follow_redirects=False)
        self.assertEqual(anon.status_code, 302)
        self.assertIn("/login", anon.headers["Location"])

        # Register Bob so we can test duplicate username/email
        self._register_and_login("Bob", "bob@example.com")
        self.client.post("/logout")

        # Register Alice and create a post
        self._register_and_login("Alice", "alice@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Alice Original Post",
                "category": "Technology",
                "content": "Testing profile update reflection.",
            },
        )

        # Duplicate email rejected
        dup_email = self.client.post(
            "/profile/edit",
            data={"username": "AliceNew", "email": "bob@example.com"},
        )
        self.assertEqual(dup_email.status_code, 400)
        self.assertIn(b"An account with this email already exists.", dup_email.data)

        # Duplicate username rejected
        dup_user = self.client.post(
            "/profile/edit",
            data={"username": "Bob", "email": "alice@example.com"},
        )
        self.assertEqual(dup_user.status_code, 400)
        self.assertIn(b"This username is already taken.", dup_user.data)

        # Valid update
        upd = self.client.post(
            "/profile/edit",
            data={"username": "AliceUpdated", "email": "alice.updated@example.com"},
            follow_redirects=True,
        )
        self.assertEqual(upd.status_code, 200)
        self.assertIn(b"Profile updated successfully.", upd.data)
        self.assertIn(b"AliceUpdated", upd.data)
        self.assertIn(b"alice.updated@example.com", upd.data)

        # Verify password and post are preserved
        with self.app.app_context():
            user = User.query.filter_by(email="alice.updated@example.com").first()
            self.assertIsNotNone(user)
            self.assertTrue(user.check_password("password123"))
            self.assertEqual(len(user.posts), 1)

        # Search by updated author username reflects the change
        search_resp = self.client.get("/?q=AliceUpdated")
        self.assertIn(b"Alice Original Post", search_resp.data)
        self.assertIn(b"AliceUpdated", search_resp.data)

    def test_seed_data_idempotent_and_searchable(self):
        # Create an existing user post first
        self._register_and_login("Creator", "creator@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "User Custom Post",
                "category": "Education",
                "content": "Should not be overwritten by seeding.",
            },
        )

        with self.app.app_context():
            first_added = seed_data()
            self.assertEqual(first_added, 45)
            self.assertEqual(Post.query.count(), 46)

            # Running seed_data() again should add 0 posts
            second_added = seed_data()
            self.assertEqual(second_added, 0)
            self.assertEqual(Post.query.count(), 46)

        # Verify search on seeded posts (partial title, content, author display name, category, combined)
        self.assertIn(b"SQLite in Production", self.client.get("/?q=SQLite").data)
        self.assertIn(b"Active Recall", self.client.get("/?q=cognitive").data)
        self.assertIn(b"Morning Routines", self.client.get("/?q=Nadia+Kapoor").data)
        self.assertIn(b"Writing Readable Python", self.client.get("/?category=Programming").data)
        self.assertIn(
            b"Evaluating AI Outputs",
            self.client.get("/?q=regression&category=Artificial+Intelligence").data,
        )

        # Verify multiple demo authors and public author profile page
        author_resp = self.client.get("/author/mayalin")
        self.assertEqual(author_resp.status_code, 200)
        self.assertIn(b"Maya Lin", author_resp.data)
        self.assertIn(b"Why Modular Architecture Matters in Web Apps", author_resp.data)


if __name__ == "__main__":
    unittest.main()
