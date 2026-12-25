import io
import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.post import Post
from config import Config


class DashboardAndEditorTestCase(unittest.TestCase):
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

    def test_dashboard_access_and_draft_workflow(self):
        # Unauthenticated -> redirect to login
        self.assertEqual(self.client.get("/posts/dashboard").status_code, 302)

        self._register_and_login("Alice", "alice@example.com")

        # Save as draft
        draft_resp = self.client.post(
            "/posts/create",
            data={
                "title": "Secret Draft",
                "category": "Technology",
                "content": "Work in progress.",
                "action": "draft",
            },
            follow_redirects=True,
        )
        self.assertEqual(draft_resp.status_code, 200)
        self.assertIn(b"Draft saved.", draft_resp.data)
        self.assertIn(b"Secret Draft", draft_resp.data)

        with self.app.app_context():
            draft_id = Post.query.filter_by(title="Secret Draft").first().id

        # Draft must NOT appear on homepage or public API
        self.assertNotIn(b"Secret Draft", self.client.get("/").data)
        self.assertEqual(len(self.client.get("/api/posts").get_json()["posts"]), 0)

        # Other user cannot view draft (403)
        self.client.post("/logout")
        self._register_and_login("Bob", "bob@example.com")
        self.assertEqual(self.client.get(f"/posts/{draft_id}").status_code, 403)
        self.assertEqual(self.client.get(f"/api/posts/{draft_id}").status_code, 403)
        self.client.post("/logout")

        # Alice publishes the draft via edit (no duplicate post created)
        self.client.post("/login", data={"email": "alice@example.com", "password": "password123"})
        pub_resp = self.client.post(
            f"/posts/{draft_id}/edit",
            data={
                "title": "Published Story",
                "category": "Technology",
                "content": "Now ready for readers.",
                "action": "publish",
            },
            follow_redirects=True,
        )
        self.assertEqual(pub_resp.status_code, 200)
        self.assertIn(b"Published Story", pub_resp.data)
        self.assertIn(b"Published Story", self.client.get("/").data)

        with self.app.app_context():
            self.assertEqual(Post.query.count(), 1)

    def test_cover_image_upload_and_author_profile_stats(self):
        self._register_and_login("Alice", "alice@example.com")

        # Invalid cover extension rejected
        bad = self.client.post(
            "/posts/create",
            data={
                "title": "Bad Cover",
                "category": "Design",
                "content": "Body",
                "cover_image": (io.BytesIO(b"bad"), "script.exe"),
            },
            content_type="multipart/form-data",
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn(b"Cover image must be PNG, JPG, JPEG, WEBP, or GIF.", bad.data)

        # Valid cover upload
        good = self.client.post(
            "/posts/create",
            data={
                "title": "With Cover",
                "category": "Design",
                "content": "Body",
                "action": "publish",
                "cover_image": (io.BytesIO(b"\x89PNG\r\n\x1a\n"), "cover.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(good.status_code, 200)
        self.assertIn(b"/static/uploads/covers/", good.data)

        with self.app.app_context():
            post = Post.query.filter_by(title="With Cover").first()
            filename = post.image_url.rsplit("/", 1)[-1]
            cover_path = os.path.join(self.app.static_folder, "uploads", "covers", filename)
            self.assertTrue(os.path.exists(cover_path))
            os.remove(cover_path)

        # Public author profile shows stats and no private email
        self.client.post("/logout")
        author_page = self.client.get("/author/Alice")
        self.assertEqual(author_page.status_code, 200)
        self.assertIn(b"1 published story", author_page.data)
        self.assertIn(b"1 total views", author_page.data)
        self.assertNotIn(b"alice@example.com", author_page.data)


if __name__ == "__main__":
    unittest.main()
