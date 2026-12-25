import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.bookmark import Bookmark
from app.models.like import Like
from app.models.post import Post
from config import Config


class EngagementTestCase(unittest.TestCase):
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

    def test_like_unlike_and_no_duplicates(self):
        self._register_and_login("Alice", "alice@example.com")
        post_id = self.client.post(
            "/api/posts",
            json={"title": "Likeable Post", "category": "Technology", "content": "Hello world."},
        ).get_json()["post"]["id"]

        # Like via AJAX
        like1 = self.client.post(
            f"/posts/{post_id}/like",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(like1.status_code, 200)
        self.assertEqual(like1.get_json(), {"liked": True, "likes_count": 1})

        # Unlike via AJAX
        like2 = self.client.post(
            f"/posts/{post_id}/like",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(like2.status_code, 200)
        self.assertEqual(like2.get_json(), {"liked": False, "likes_count": 0})

        # Unauthenticated like -> 401 on API, redirect on web
        self.client.post("/logout")
        self.assertEqual(self.client.post(f"/api/posts/{post_id}/like").status_code, 401)
        self.assertEqual(self.client.post(f"/posts/{post_id}/like").status_code, 302)

    def test_bookmark_persistence_and_saved_blogs_page(self):
        self._register_and_login("Alice", "alice@example.com")
        post_id = self.client.post(
            "/api/posts",
            json={"title": "Saved Story", "category": "Design", "content": "Worth saving."},
        ).get_json()["post"]["id"]

        # Bookmark
        bm1 = self.client.post(
            f"/posts/{post_id}/bookmark",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(bm1.get_json(), {"bookmarked": True})

        # Logout and login again -> bookmark persists
        self.client.post("/logout")
        self._register_and_login("Bob", "bob@example.com")
        bob_saved = self.client.get("/posts/saved")
        self.assertNotIn(b"Saved Story", bob_saved.data)
        self.client.post("/logout")

        self.client.post("/login", data={"email": "alice@example.com", "password": "password123"})
        alice_saved = self.client.get("/posts/saved")
        self.assertEqual(alice_saved.status_code, 200)
        self.assertIn(b"Saved Story", alice_saved.data)

        # Unbookmark
        bm2 = self.client.post(
            f"/posts/{post_id}/bookmark",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(bm2.get_json(), {"bookmarked": False})
        self.assertNotIn(b"Saved Story", self.client.get("/posts/saved").data)

    def test_views_reading_time_and_share_links(self):
        self._register_and_login("Alice", "alice@example.com")
        long_content = " ".join(["word"] * 420)  # 420 words -> 3 min read
        post_id = self.client.post(
            "/api/posts",
            json={"title": "Long Read", "category": "Science", "content": long_content},
        ).get_json()["post"]["id"]

        # First visit increments views to 1
        detail1 = self.client.get(f"/posts/{post_id}")
        self.assertEqual(detail1.status_code, 200)
        self.assertIn(b"3 min read", detail1.data)
        self.assertIn(b"1 views", detail1.data)
        self.assertIn(b"Copy Link", detail1.data)
        self.assertIn(b"wa.me", detail1.data)

        # Refresh in same session does NOT increment views again
        detail2 = self.client.get(f"/posts/{post_id}")
        self.assertIn(b"1 views", detail2.data)

    def test_sorting_and_pagination_with_filters(self):
        self._register_and_login("Alice", "alice@example.com")
        for i in range(11):
            self.client.post(
                "/api/posts",
                json={"title": f"Post {i}", "category": "Technology", "content": "Content."},
            )

        # Page 1 has 9 posts, Page 2 has 2 posts
        page1 = self.client.get("/?category=Technology&sort=oldest&page=1")
        self.assertIn(b"Page 1 of 2", page1.data)
        self.assertIn(b"Post 0", page1.data)

        page2 = self.client.get("/?category=Technology&sort=oldest&page=2")
        self.assertIn(b"Page 2 of 2", page2.data)
        self.assertIn(b"Post 10", page2.data)

        # API pagination & sorting
        api_p2 = self.client.get("/api/posts?category=Technology&sort=oldest&page=2")
        self.assertEqual(api_p2.status_code, 200)
        data = api_p2.get_json()
        self.assertEqual(data["page"], 2)
        self.assertEqual(data["pages"], 2)
        self.assertEqual(data["total"], 11)
        self.assertEqual(len(data["posts"]), 2)


if __name__ == "__main__":
    unittest.main()
