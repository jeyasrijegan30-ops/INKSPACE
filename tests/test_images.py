import io
import os
import struct
import tempfile
import unittest

from app import create_app
from app.extensions import db
from app.models.post import Post
from app.models.user import User
from config import Config

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    + struct.pack(">I", 13)
    + b"IHDR"
    + struct.pack(">IIBBBBB", 10, 10, 8, 2, 0, 0, 0)
)


class ImageUploadTestCase(unittest.TestCase):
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

    def _register_and_login(self, username="Alice", email="alice@example.com", password="password123"):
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

    def test_profile_banner_and_avatar_replace_and_remove(self):
        self._register_and_login()

        # Upload avatar + cover banner
        resp = self.client.post(
            "/settings/profile",
            data={
                "username": "Alice",
                "email": "alice@example.com",
                "avatar": (io.BytesIO(VALID_PNG_BYTES), "avatar.png"),
                "cover_image": (io.BytesIO(VALID_PNG_BYTES), "banner.png"),
            },
            content_type="multipart/form-data",
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Profile settings saved.", resp.data)

        with self.app.app_context():
            user = User.query.filter_by(email="alice@example.com").first()
            self.assertIsNotNone(user.avatar_filename)
            self.assertIsNotNone(user.cover_filename)

        # Public author profile shows banner
        pub = self.client.get("/author/Alice")
        self.assertIn(b"profile-banner", pub.data)

        # Remove both avatar and cover banner
        rem = self.client.post(
            "/settings/profile",
            data={
                "username": "Alice",
                "email": "alice@example.com",
                "remove_avatar": "1",
                "remove_cover": "1",
            },
            follow_redirects=True,
        )
        self.assertEqual(rem.status_code, 200)
        with self.app.app_context():
            user = User.query.filter_by(email="alice@example.com").first()
            self.assertIsNone(user.avatar_filename)
            self.assertIsNone(user.cover_filename)

    def test_inline_image_upload_and_cover_removal(self):
        self._register_and_login()

        # Inline image upload
        bad_inline = self.client.post(
            "/posts/upload-inline-image",
            data={"image": (io.BytesIO(b"bad"), "bad.txt")},
            content_type="multipart/form-data",
        )
        self.assertEqual(bad_inline.status_code, 400)

        good_inline = self.client.post(
            "/posts/upload-inline-image",
            data={"image": (io.BytesIO(VALID_PNG_BYTES), "photo.png")},
            content_type="multipart/form-data",
        )
        self.assertEqual(good_inline.status_code, 200)
        inline_url = good_inline.get_json()["url"]
        self.assertIn("/static/uploads/inline/", inline_url)

        # Clean up inline file
        inline_name = inline_url.rsplit("/", 1)[-1]
        inline_path = os.path.join(self.app.static_folder, "uploads", "inline", inline_name)
        if os.path.exists(inline_path):
            os.remove(inline_path)

        # Create post with cover, then remove cover on edit
        self.client.post(
            "/posts/create",
            data={
                "title": "Cover Post",
                "category": "Design",
                "content": "Body",
                "image_url": "https://example.com/pic.jpg",
                "action": "publish",
            },
        )
        with self.app.app_context():
            post_id = Post.query.first().id

        # Edit without changing image_url or uploading -> preserves existing image_url
        self.client.post(
            f"/posts/{post_id}/edit",
            data={
                "title": "Cover Post Updated",
                "category": "Design",
                "content": "Body",
                "image_url": "",
                "action": "publish",
            },
        )
        with self.app.app_context():
            self.assertEqual(
                db.session.get(Post, post_id).image_url, "https://example.com/pic.jpg"
            )

        self.client.post(
            f"/posts/{post_id}/edit",
            data={
                "title": "Cover Post",
                "category": "Design",
                "content": "Body",
                "image_url": "https://example.com/pic.jpg",
                "remove_cover": "1",
                "action": "publish",
            },
        )
        with self.app.app_context():
            self.assertIsNone(db.session.get(Post, post_id).image_url)


if __name__ == "__main__":
    unittest.main()
