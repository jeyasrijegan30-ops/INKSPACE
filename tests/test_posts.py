import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.post import Post
from app.models.user import User
from config import Config


class PostTestCase(unittest.TestCase):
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

    def test_create_view_edit_delete_and_relationships(self):
        # Unauthenticated user cannot access create page
        anon_resp = self.client.get("/posts/create", follow_redirects=False)
        self.assertEqual(anon_resp.status_code, 302)
        self.assertIn("/login", anon_resp.headers["Location"])

        # Log in as Alice and create a post
        self._register_and_login("Alice", "alice@example.com")
        create_resp = self.client.post(
            "/posts/create",
            data={
                "title": "My First Story",
                "category": "Technology",
                "image_url": "https://example.com/cover.jpg",
                "content": "This is the full content of my first story on INKSPACE.",
            },
            follow_redirects=True,
        )
        self.assertEqual(create_resp.status_code, 200)
        self.assertIn(b"Blog post published!", create_resp.data)
        self.assertIn(b"My First Story", create_resp.data)

        # Verify database record and User <-> Post relationship
        with self.app.app_context():
            alice = User.query.filter_by(email="alice@example.com").first()
            post = Post.query.filter_by(title="My First Story").first()
            self.assertIsNotNone(post)
            self.assertEqual(post.author_id, alice.id)
            self.assertEqual(post.author.username, "Alice")
            self.assertEqual(len(alice.posts), 1)
            post_id = post.id

        # Home page displays the post card
        home_resp = self.client.get("/")
        self.assertEqual(home_resp.status_code, 200)
        self.assertIn(b"My First Story", home_resp.data)
        self.assertIn(b"Technology", home_resp.data)

        # Owner can edit the post
        edit_resp = self.client.post(
            f"/posts/{post_id}/edit",
            data={
                "title": "My Updated Story",
                "category": "Design",
                "image_url": "",
                "content": "Updated content.",
            },
            follow_redirects=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        self.assertIn(b"Blog post updated.", edit_resp.data)
        self.assertIn(b"My Updated Story", edit_resp.data)

        # Owner can delete the post
        del_resp = self.client.post(f"/posts/{post_id}/delete", follow_redirects=True)
        self.assertEqual(del_resp.status_code, 200)
        self.assertIn(b"Blog post deleted.", del_resp.data)

        with self.app.app_context():
            self.assertIsNone(db.session.get(Post, post_id))

    def test_unauthorized_edit_and_delete_blocked(self):
        # Alice creates a post
        self._register_and_login("Alice", "alice@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Alice Private Draft",
                "category": "Lifestyle",
                "content": "Only Alice should edit or delete this.",
            },
        )
        with self.app.app_context():
            post_id = Post.query.first().id

        self.client.post("/logout")

        # Bob logs in and tries to edit/delete Alice's post
        self._register_and_login("Bob", "bob@example.com")
        edit_get = self.client.get(f"/posts/{post_id}/edit")
        self.assertEqual(edit_get.status_code, 403)

        edit_post = self.client.post(
            f"/posts/{post_id}/edit",
            data={"title": "Hacked", "category": "Other", "content": "Hacked"},
        )
        self.assertEqual(edit_post.status_code, 403)

        delete_post = self.client.post(f"/posts/{post_id}/delete")
        self.assertEqual(delete_post.status_code, 403)

        # Verify post is unchanged
        with self.app.app_context():
            post = db.session.get(Post, post_id)
            self.assertIsNotNone(post)
            self.assertEqual(post.title, "Alice Private Draft")


if __name__ == "__main__":
    unittest.main()
