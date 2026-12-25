import io
import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.user import User
from config import Config


class SettingsTestCase(unittest.TestCase):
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

    def _register_and_login(self, username="Elena", email="elena@example.com", password="password123"):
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

    def test_profile_settings_and_avatar_upload(self):
        self._register_and_login()

        # Invalid avatar extension rejected
        bad_avatar = self.client.post(
            "/settings/profile",
            data={
                "display_name": "Elena Vance",
                "username": "Elena",
                "email": "elena@example.com",
                "bio": "Writer and researcher.",
                "website_url": "https://elena.dev",
                "avatar": (io.BytesIO(b"not-an-image"), "malware.exe"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertIn(b"Avatar must be a PNG, JPG, JPEG, WEBP, or GIF image.", bad_avatar.data)

        # Valid profile update with PNG avatar
        good_resp = self.client.post(
            "/settings/profile",
            data={
                "display_name": "Elena Vance",
                "username": "ElenaV",
                "email": "elena@example.com",
                "bio": "Writer and researcher.",
                "website_url": "https://elena.dev",
                "avatar": (io.BytesIO(b"\x89PNG\r\n\x1a\n"), "avatar.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(good_resp.status_code, 200)
        self.assertIn(b"Profile settings saved.", good_resp.data)

        with self.app.app_context():
            user = User.query.filter_by(email="elena@example.com").first()
            self.assertEqual(user.display_name, "Elena Vance")
            self.assertEqual(user.username, "ElenaV")
            self.assertEqual(user.bio, "Writer and researcher.")
            self.assertEqual(user.website_url, "https://elena.dev")
            self.assertIsNotNone(user.avatar_filename)
            avatar_path = os.path.join(
                self.app.static_folder, "uploads", "avatars", user.avatar_filename
            )
            self.assertTrue(os.path.exists(avatar_path))
            os.remove(avatar_path)

    def test_appearance_persistence_across_pages(self):
        self._register_and_login()

        resp = self.client.post(
            "/settings/appearance",
            data={
                "theme_preference": "dark",
                "accent_color": "forest",
                "font_size": "large",
                "reading_layout": "compact",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Appearance preferences saved.", resp.data)

        # Verify preferences are applied on homepage and profile
        for path in ("/", "/profile", "/settings"):
            page = self.client.get(path)
            self.assertIn(b'data-theme="dark"', page.data)
            self.assertIn(b'data-accent="forest"', page.data)
            self.assertIn(b'data-font-size="large"', page.data)
            self.assertIn(b'data-layout="compact"', page.data)

    def test_change_password(self):
        self._register_and_login()

        # Wrong current password
        bad = self.client.post(
            "/settings/account/password",
            data={
                "current_password": "wrongpassword",
                "new_password": "newpassword123",
                "confirm_password": "newpassword123",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Current password is incorrect.", bad.data)

        # Valid password change
        good = self.client.post(
            "/settings/account/password",
            data={
                "current_password": "password123",
                "new_password": "newpassword123",
                "confirm_password": "newpassword123",
            },
            follow_redirects=True,
        )
        self.assertIn(b"Password updated successfully.", good.data)

        # Verify login with new password works
        self.client.post("/logout")
        login_resp = self.client.post(
            "/login",
            data={"email": "elena@example.com", "password": "newpassword123"},
            follow_redirects=True,
        )
        self.assertIn(b"Welcome back, Elena!", login_resp.data)


if __name__ == "__main__":
    unittest.main()

    def test_navbar_dropdown_and_settings_readonly_overview(self):
        self._register_and_login()

        # Navbar has dropdown with My Profile, Settings, Appearance, Logout
        home = self.client.get("/")
        self.assertIn(b'id="userDropdownBtn"', home.data)
        self.assertIn(b"My Profile", home.data)
        self.assertIn(b"/settings?tab=appearance", home.data)

        # /settings defaults to read-only profile overview (no edit form)
        overview = self.client.get("/settings")
        self.assertEqual(overview.status_code, 200)
        self.assertNotIn(b'action="/settings/profile"', overview.data)
        self.assertIn(b"/settings?tab=profile&amp;edit=1", overview.data)

        # /settings?tab=profile&edit=1 shows the editable profile form
        edit_view = self.client.get("/settings?tab=profile&edit=1")
        self.assertEqual(edit_view.status_code, 200)
        self.assertIn(b'action="/settings/profile"', edit_view.data)
