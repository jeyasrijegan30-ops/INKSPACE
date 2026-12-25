import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.comment import Comment
from app.models.post import Post
from app.models.user import User
from config import Config


class SearchAndCommentsTestCase(unittest.TestCase):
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

    def test_search_and_category_filtering(self):
        self._register_and_login("Alice", "alice@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Flask Architecture",
                "category": "Technology",
                "content": "Building modular web apps with SQLAlchemy.",
            },
        )
        self.client.post("/logout")

        self._register_and_login("Bob", "bob@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Minimalist Typography",
                "category": "Design",
                "content": "Clean layouts and readable fonts.",
            },
        )

        # Search by title
        r_title = self.client.get("/?q=Flask")
        self.assertIn(b"Flask Architecture", r_title.data)
        self.assertNotIn(b"Minimalist Typography", r_title.data)

        # Search by content
        r_content = self.client.get("/?q=readable")
        self.assertIn(b"Minimalist Typography", r_content.data)
        self.assertNotIn(b"Flask Architecture", r_content.data)

        # Search by author username
        r_author = self.client.get("/?q=Alice")
        self.assertIn(b"Flask Architecture", r_author.data)
        self.assertNotIn(b"Minimalist Typography", r_author.data)

        # Category filtering
        r_cat = self.client.get("/?category=Design")
        self.assertIn(b"Minimalist Typography", r_cat.data)
        self.assertNotIn(b"Flask Architecture", r_cat.data)

        # Combined search and category filtering
        r_combo = self.client.get("/?q=Flask&category=Technology")
        self.assertIn(b"Flask Architecture", r_combo.data)

        r_combo_miss = self.client.get("/?q=Flask&category=Design")
        self.assertNotIn(b"Flask Architecture", r_combo_miss.data)
        self.assertIn(b"No stories matched your search or category filter.", r_combo_miss.data)

        # Empty search results
        r_empty = self.client.get("/?q=nonexistentkeywordxyz")
        self.assertIn(b"No stories matched your search or category filter.", r_empty.data)

    def test_comments_crud_authorization_and_relationships(self):
        # Alice creates a post
        self._register_and_login("Alice", "alice@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Discussion Post",
                "category": "Culture",
                "content": "Let us discuss.",
            },
        )
        with self.app.app_context():
            post_id = Post.query.first().id
        self.client.post("/logout")

        # Bob logs in and adds a comment
        self._register_and_login("Bob", "bob@example.com")
        add_resp = self.client.post(
            f"/posts/{post_id}/comments",
            data={"content": "Great insights, Alice!"},
            follow_redirects=True,
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertIn(b"Comment added.", add_resp.data)
        self.assertIn(b"Great insights, Alice!", add_resp.data)

        # Verify database relationships
        with self.app.app_context():
            bob = User.query.filter_by(email="bob@example.com").first()
            post = db.session.get(Post, post_id)
            comment = Comment.query.first()
            self.assertIsNotNone(comment)
            self.assertEqual(comment.author.username, "Bob")
            self.assertEqual(comment.post.title, "Discussion Post")
            self.assertEqual(len(bob.comments), 1)
            self.assertEqual(len(post.comments), 1)
            comment_id = comment.id

        self.client.post("/logout")

        # Charlie cannot delete Bob's comment on Alice's post
        self._register_and_login("Charlie", "charlie@example.com")
        unauth_del = self.client.post(f"/posts/{post_id}/comments/{comment_id}/delete")
        self.assertEqual(unauth_del.status_code, 403)
        self.client.post("/logout")

        # Bob can delete his own comment
        self.client.post("/login", data={"email": "bob@example.com", "password": "password123"})
        own_del = self.client.post(
            f"/posts/{post_id}/comments/{comment_id}/delete",
            follow_redirects=True,
        )
        self.assertEqual(own_del.status_code, 200)
        self.assertIn(b"Comment deleted.", own_del.data)

        with self.app.app_context():
            self.assertIsNone(db.session.get(Comment, comment_id))


if __name__ == "__main__":
    unittest.main()
