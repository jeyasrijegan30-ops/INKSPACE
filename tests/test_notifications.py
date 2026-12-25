import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.comment import Comment
from app.models.notification import Notification
from app.models.post import Post
from app.models.user import User
from config import Config


class NotificationsTestCase(unittest.TestCase):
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

    def test_all_notification_types_and_self_suppression(self):
        # Unauthenticated access to /notifications -> redirect
        self.assertEqual(self.client.get("/notifications/").status_code, 302)

        # Alice creates a post
        self._register_and_login("Alice", "alice@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Alice Story",
                "category": "Technology",
                "content": "Content here.",
                "action": "publish",
            },
        )
        with self.app.app_context():
            alice_id = User.query.filter_by(username="Alice").first().id
            post_id = Post.query.first().id

        # Self-like and self-comment must NOT create notifications
        self.client.post(f"/posts/{post_id}/like")
        self.client.post(f"/posts/{post_id}/comments", data={"content": "My own comment"})
        with self.app.app_context():
            self.assertEqual(Notification.query.filter_by(recipient_id=alice_id).count(), 0)
            alice_comment_id = Comment.query.first().id
        self.client.post("/logout")

        # Bob likes, comments, replies to Alice's comment, and follows Alice
        self._register_and_login("Bob", "bob@example.com")
        self.client.post(f"/posts/{post_id}/like")
        self.client.post(f"/posts/{post_id}/comments", data={"content": "Nice post!"})
        self.client.post(
            f"/posts/{post_id}/comments",
            data={"content": "Replying to you", "parent_id": alice_comment_id},
        )
        self.client.post("/author/Alice/follow")
        self.client.post("/logout")

        with self.app.app_context():
            types = {
                n.notification_type
                for n in Notification.query.filter_by(recipient_id=alice_id).all()
            }
            self.assertEqual(types, {"like", "comment", "reply", "follow"})
            bob_id = User.query.filter_by(username="Bob").first().id

        # Alice publishes a new post -> Bob (follower) gets new_post notification
        self.client.post("/login", data={"email": "alice@example.com", "password": "password123"})
        self.client.post(
            "/posts/create",
            data={
                "title": "Second Story",
                "category": "Technology",
                "content": "Another story.",
                "action": "publish",
            },
        )
        with self.app.app_context():
            bob_notifs = Notification.query.filter_by(recipient_id=bob_id).all()
            self.assertEqual(len(bob_notifs), 1)
            self.assertEqual(bob_notifs[0].notification_type, "new_post")

    def test_notification_management_and_ownership(self):
        self._register_and_login("Alice", "alice@example.com")
        self.client.post(
            "/posts/create",
            data={"title": "Story", "category": "Technology", "content": "Body", "action": "publish"},
        )
        with self.app.app_context():
            post_id = Post.query.first().id
        self.client.post("/logout")

        self._register_and_login("Bob", "bob@example.com")
        self.client.post(f"/posts/{post_id}/like")

        with self.app.app_context():
            notif_id = Notification.query.first().id

        # Bob cannot mark read or delete Alice's notification (403)
        self.assertEqual(self.client.post(f"/notifications/{notif_id}/read").status_code, 403)
        self.assertEqual(self.client.post(f"/notifications/{notif_id}/delete").status_code, 403)
        self.client.post("/logout")

        # Alice marks read, marks all read, deletes, and clears
        self.client.post("/login", data={"email": "alice@example.com", "password": "password123"})
        r1 = self.client.post(
            f"/notifications/{notif_id}/read",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.get_json(), {"is_read": True, "unread_count": 0})

        r2 = self.client.post(
            "/notifications/read-all",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(r2.get_json(), {"unread_count": 0})

        r3 = self.client.post(
            f"/notifications/{notif_id}/delete",
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(r3.status_code, 200)
        with self.app.app_context():
            self.assertEqual(Notification.query.count(), 0)


if __name__ == "__main__":
    unittest.main()

    def test_dev_seed_notifications_idempotent_and_blocked_in_prod(self):
        self._register_and_login("Alice", "alice@example.com")
        self.client.post("/logout")
        self._register_and_login("Bob", "bob@example.com")

        # Seed sample notifications in testing/dev mode
        r1 = self.client.post("/notifications/dev-seed", follow_redirects=True)
        self.assertEqual(r1.status_code, 200)
        self.assertNotIn(b"[Sample]", r1.data)

        with self.app.app_context():
            count1 = Notification.query.count()
            self.assertEqual(count1, 6)
            follow_notif = Notification.query.filter_by(notification_type="follow").first()
            follow_id = follow_notif.id

        # Clicking notification via /open marks it read and redirects to actor profile
        open_resp = self.client.get(f"/notifications/{follow_id}/open", follow_redirects=False)
        self.assertEqual(open_resp.status_code, 302)
        self.assertIn("/author/", open_resp.headers["Location"])
        with self.app.app_context():
            self.assertTrue(db.session.get(Notification, follow_id).is_read)

        # Running again does not duplicate
        self.client.post("/notifications/dev-seed", follow_redirects=True)
        with self.app.app_context():
            self.assertEqual(Notification.query.count(), 6)

        # Blocked in production (DEBUG=False, TESTING=False)
        self.app.debug = False
        self.app.testing = False
        prod_resp = self.client.post("/notifications/dev-seed")
        self.assertEqual(prod_resp.status_code, 403)
