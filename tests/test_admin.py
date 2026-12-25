import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.audit_log import AuditLog
from app.models.category import Category
from app.models.comment import Comment
from app.models.post import Post
from app.models.user import User
from config import Config


class AdminTestCase(unittest.TestCase):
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

    def _register(self, username, email, password="password123", is_admin=False):
        self.client.post(
            "/register",
            data={
                "username": username,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
        )
        if is_admin:
            with self.app.app_context():
                u = User.query.filter_by(email=email).first()
                u.is_admin = True
                db.session.commit()

    def _login(self, email, password="password123"):
        return self.client.post("/login", data={"email": email, "password": password})

    def _login_admin(self, email, password="password123"):
        return self.client.post("/admin/login", data={"email": email, "password": password})

    def test_admin_authorization_enforced(self):
        # Unauthenticated -> redirect to /admin/login
        self.assertEqual(self.client.get("/admin/").status_code, 302)

        # Ordinary user -> 403
        self._register("RegularUser", "user@example.com")
        self._login("user@example.com")
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        self.assertEqual(self.client.get("/admin/users").status_code, 403)
        self.assertEqual(self.client.get("/admin/categories").status_code, 403)

    def test_admin_user_blog_category_comment_and_audit(self):
        self._register("AdminUser", "admin@example.com", is_admin=True)
        self._register("Bob", "bob@example.com")

        # Bob creates a post and a comment
        self._login("bob@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "Bob Post",
                "category": "Technology",
                "content": "Some content.",
                "action": "publish",
            },
        )
        with self.app.app_context():
            bob_id = User.query.filter_by(email="bob@example.com").first().id
            post_id = Post.query.first().id
        self.client.post(f"/posts/{post_id}/comments", data={"content": "Spam comment"})
        with self.app.app_context():
            comment_id = Comment.query.first().id
        self.client.post("/logout")

        # Admin logs in via /admin/login
        self._login_admin("admin@example.com")
        ov = self.client.get("/admin/")
        self.assertEqual(ov.status_code, 200)
        self.assertIn(b"Platform Overview", ov.data)

        # Deactivate Bob -> Bob cannot log in
        self.client.post(f"/admin/users/{bob_id}/toggle-active", follow_redirects=True)
        self.client.post("/logout")
        bad_login = self._login("bob@example.com")
        self.assertEqual(bad_login.status_code, 403)
        self.assertIn(b"deactivated", bad_login.data)

        # Admin logs back in, adds & renames & safely blocks deleting used category
        self._login_admin("admin@example.com")
        self.client.post("/admin/categories/add", data={"name": "UnusedCat"})
        with self.app.app_context():
            unused_id = Category.query.filter_by(name="UnusedCat").first().id
            tech_id = Category.query.filter_by(name="Technology").first().id

        # Cannot delete Technology (in use)
        del_tech = self.client.post(f"/admin/categories/{tech_id}/delete", follow_redirects=True)
        self.assertIn(b"Cannot delete", del_tech.data)

        # Can delete UnusedCat
        del_unused = self.client.post(f"/admin/categories/{unused_id}/delete", follow_redirects=True)
        self.assertIn(b"deleted", del_unused.data)

        # Delete comment and post
        self.client.post(f"/admin/comments/{comment_id}/delete")
        self.client.post(f"/admin/posts/{post_id}/delete")

        # Analytics page loads
        self.assertEqual(self.client.get("/admin/analytics").status_code, 200)

        # Verify audit logs recorded
        with self.app.app_context():
            self.assertGreaterEqual(AuditLog.query.count(), 4)


if __name__ == "__main__":
    unittest.main()

    def test_three_account_admin_switching_and_notification_isolation(self):
        self._register("AdminAcc", "adminacc@example.com", is_admin=True)
        self._register("UserA", "usera@example.com", is_admin=False)
        self._register("UserB", "userb@example.com", is_admin=False)

        # 1. Admin logs in via /admin/login -> Admin Dashboard accessible
        self._login_admin("adminacc@example.com")
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.client.post("/admin/logout")

        # 2. User A logs in -> Admin Portal link visible, 403 on /admin/, creates post
        self._login("usera@example.com")
        a_home = self.client.get("/")
        self.assertIn(b"Admin Portal", a_home.data)
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        self.client.post(
            "/posts/create",
            data={"title": "Story A", "category": "Technology", "content": "Hello.", "action": "publish"},
        )
        with self.app.app_context():
            post_id = Post.query.filter_by(title="Story A").first().id
        self.client.post("/logout")

        # 3. User B follows, likes, and comments on User A's story
        self._login("userb@example.com")
        self.client.post("/author/UserA/follow")
        self.client.post(f"/posts/{post_id}/like")
        self.client.post(f"/posts/{post_id}/comments", data={"content": "Great read!"})
        # User B should have 0 notifications
        b_notifs = self.client.get("/notifications/")
        self.assertIn(b"No notifications yet", b_notifs.data)
        self.client.post("/logout")

        # 4. User A logs in -> sees 3 unread notifications, marks 1 read -> 2 unread
        self._login("usera@example.com")
        a_home2 = self.client.get("/")
        self.assertIn(b">3</span>", a_home2.data)
        from app.models.notification import Notification
        with self.app.app_context():
            user_a = User.query.filter_by(username="UserA").first()
            first_notif_id = Notification.query.filter_by(recipient_id=user_a.id).first().id
        self.client.post(f"/notifications/{first_notif_id}/read")

        # Logout and login again -> 2 unread persists
        self.client.post("/logout")
        self._login("usera@example.com")
        a_home3 = self.client.get("/")
        self.assertIn(b">2</span>", a_home3.data)

    def test_submission_approval_and_rejection_workflow(self):
        self._register("AdminAcc", "adminacc@example.com", is_admin=True)
        self._register("UserA", "usera@example.com")
        self._register("UserB", "userb@example.com")

        # User A submits story for review
        self._login("usera@example.com")
        sub_a = self.client.post(
            "/posts/create",
            data={
                "title": "A Pending Story",
                "category": "Technology",
                "content": "Waiting for review.",
                "action": "submit",
            },
            follow_redirects=True,
        )
        self.assertEqual(sub_a.status_code, 200)
        self.assertIn(b"Story submitted for admin review!", sub_a.data)
        self.assertNotIn(b"A Pending Story", self.client.get("/").data)

        with self.app.app_context():
            post_a_id = Post.query.filter_by(title="A Pending Story").first().id

        # Normal user cannot approve their own story
        self.assertEqual(self.client.post(f"/admin/posts/{post_a_id}/approve").status_code, 403)
        self.client.post("/logout")

        # User B submits story for review
        self._login("userb@example.com")
        self.client.post(
            "/posts/create",
            data={
                "title": "B Pending Story",
                "category": "Design",
                "content": "Needs work.",
                "action": "submit",
            },
        )
        with self.app.app_context():
            post_b_id = Post.query.filter_by(title="B Pending Story").first().id
        self.client.post("/logout")

        # Admin sees notifications, approves A, rejects B with reason
        self._login_admin("adminacc@example.com")
        ov = self.client.get("/admin/")
        self.assertIn(b"A Pending Story", ov.data)
        self.assertIn(b"B Pending Story", ov.data)

        self.client.post(f"/admin/posts/{post_a_id}/approve")
        self.client.post(f"/admin/posts/{post_b_id}/reject", data={"reason": "Needs more detail."})
        self.client.post("/logout")

        # Public homepage shows A, not B
        home = self.client.get("/")
        self.assertIn(b"A Pending Story", home.data)
        self.assertNotIn(b"B Pending Story", home.data)

        # User B sees rejection reason in dashboard
        self._login("userb@example.com")
        dash_b = self.client.get("/posts/dashboard?tab=rejected")
        self.assertIn(b"B Pending Story", dash_b.data)
        self.assertIn(b"Needs more detail.", dash_b.data)

    def test_separate_admin_login_and_session_isolation(self):
        self._register("Jeyasrij", "jeyasrij@example.com", is_admin=True)
        self._register("Arjunkumar", "arjun@example.com", is_admin=False)

        # Normal user cannot sign in via /admin/login -> 403
        bad_admin = self.client.post(
            "/admin/login",
            data={"email": "arjun@example.com", "password": "password123"},
        )
        self.assertEqual(bad_admin.status_code, 403)
        self.assertIn(b"Admin privileges are required", bad_admin.data)

        # Admin signs in via /admin/login -> redirects to /admin/, sets admin_id
        ok_admin = self.client.post(
            "/admin/login",
            data={"email": "Jeyasrij", "password": "password123"},
            follow_redirects=False,
        )
        self.assertEqual(ok_admin.status_code, 302)
        self.assertTrue(ok_admin.headers["Location"].endswith("/admin/"))
        with self.client.session_transaction() as sess:
            self.assertIsNotNone(sess.get("admin_id"))

        # Normal user logs in via /login -> BOTH user_id AND admin_id coexist!
        self._login("arjun@example.com")
        with self.client.session_transaction() as sess:
            self.assertIsNotNone(sess.get("user_id"))
            self.assertIsNotNone(sess.get("admin_id"))

        # Admin logs out via /admin/logout -> admin_id cleared, user_id preserved!
        self.client.post("/admin/logout")
        with self.client.session_transaction() as sess:
            self.assertIsNone(sess.get("admin_id"))
            self.assertIsNotNone(sess.get("user_id"))
        self.assertEqual(self.client.get("/admin/").status_code, 403)

    def test_admin_activity_monitoring_and_read_all(self):
        self._register("Jeyasrij", "jeyasrij@example.com", is_admin=True)
        self._register("Arjunkumar", "arjun@example.com", is_admin=False)

        # Jeyasrij publishes a post
        self._login("jeyasrij@example.com")
        self.client.post(
            "/posts/create",
            data={"title": "Travel Memories", "category": "Travel", "content": "Body", "action": "publish"},
        )
        with self.app.app_context():
            post_id = Post.query.filter_by(title="Travel Memories").first().id
        self.client.post("/logout")

        # Arjunkumar likes, comments, and follows Jeyasrij
        self._login("arjun@example.com")
        self.client.post(f"/posts/{post_id}/like")
        self.client.post(f"/posts/{post_id}/comments", data={"content": "Great!"})
        self.client.post("/author/Jeyasrij/follow")

        # Admin views /admin/activities
        self._login_admin("jeyasrij@example.com")
        act_page = self.client.get("/admin/activities?type=like")
        self.assertEqual(act_page.status_code, 200)
        self.assertIn(b"Arjunkumar liked the story", act_page.data)

        # Mark all read
        self.client.post("/admin/activities/read-all")
        from app.models.activity_log import ActivityLog

        with self.app.app_context():
            self.assertEqual(ActivityLog.query.filter_by(is_read=False).count(), 0)
