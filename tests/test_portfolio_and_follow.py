import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.follow import Follow
from app.models.user import User
from config import Config


class PortfolioAndFollowTestCase(unittest.TestCase):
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

    def test_explore_authors_and_follow_lists(self):
        self._register_and_login("Alice", "alice@example.com")
        self.client.post("/logout")

        self._register_and_login("Bob", "bob@example.com")
        # Self-follow prevented
        self_follow = self.client.post("/author/Bob/follow", follow_redirects=True)
        self.assertIn(b"You cannot follow yourself.", self_follow.data)

        # Bob follows Alice
        self.client.post("/author/Alice/follow")
        with self.app.app_context():
            alice = User.query.filter_by(username="Alice").first()
            bob = User.query.filter_by(username="Bob").first()
            self.assertEqual(Follow.query.filter_by(follower_id=bob.id, following_id=alice.id).count(), 1)

        # Followers & Following lists
        followers_page = self.client.get("/author/Alice/followers")
        self.assertEqual(followers_page.status_code, 200)
        self.assertIn(b"Bob", followers_page.data)

        following_page = self.client.get("/author/Bob/following")
        self.assertEqual(following_page.status_code, 200)
        self.assertIn(b"Alice", following_page.data)

        # Explore Authors & search
        explore = self.client.get("/authors?q=Alice")
        self.assertEqual(explore.status_code, 200)
        self.assertIn(b"Alice", explore.data)
        self.assertIn(b"1 follower", explore.data)

        # Dashboard shows following count
        dash = self.client.get("/posts/dashboard")
        self.assertEqual(dash.status_code, 200)
        self.assertIn(b"Following", dash.data)


if __name__ == "__main__":
    unittest.main()

    def test_three_account_follow_unfollow_counts_and_profile_sync(self):
        self._register_and_login("AdminUser", "admin@example.com")
        self.client.post("/logout")
        self._register_and_login("UserA", "a@example.com")
        self.client.post("/logout")
        self._register_and_login("UserB", "b@example.com")
        self.client.post("/logout")

        # UserA follows UserB
        self.client.post("/login", data={"email": "a@example.com", "password": "password123"})
        self.client.post("/author/UserB/follow")

        # UserA /profile shows 0 followers, 1 following
        prof_a = self.client.get("/profile")
        self.assertIn(b"0 followers", prof_a.data)
        self.assertIn(b"1 following", prof_a.data)

        # UserB /author/UserB shows 1 followers, 0 following
        prof_b = self.client.get("/author/UserB")
        self.assertIn(b"1 followers", prof_b.data)
        self.assertIn(b"0 following", prof_b.data)

        # UserA unfollows UserB -> counts return to 0
        self.client.post("/author/UserB/follow")
        prof_b_after = self.client.get("/author/UserB")
        self.assertIn(b"0 followers", prof_b_after.data)
        prof_a_after = self.client.get("/profile")
        self.assertIn(b"0 following", prof_a_after.data)
