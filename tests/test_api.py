import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from config import Config


class ApiTestCase(unittest.TestCase):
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

    def test_health_endpoint(self):
        resp = self.client.get("/api/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["app"], "INKSPACE")

    def test_posts_api_crud_search_and_permissions(self):
        # Unauthenticated create -> 401
        unauth = self.client.post(
            "/api/posts",
            json={"title": "No Auth", "category": "Tech", "content": "Body"},
        )
        self.assertEqual(unauth.status_code, 401)

        # Log in as Alice and create post
        self._register_and_login("Alice", "alice@example.com")

        # Invalid payload -> 400
        bad_create = self.client.post("/api/posts", json={"title": ""})
        self.assertEqual(bad_create.status_code, 400)

        # Valid create -> 201
        create_resp = self.client.post(
            "/api/posts",
            json={
                "title": "API Driven Flask",
                "category": "Technology",
                "content": "Building clean REST APIs.",
            },
        )
        self.assertEqual(create_resp.status_code, 201)
        post_data = create_resp.get_json()["post"]
        post_id = post_data["id"]
        self.assertEqual(post_data["author"]["username"], "Alice")
        self.assertNotIn("password_hash", post_data["author"])
        self.assertNotIn("email", post_data["author"])

        # List posts with search & category filter
        list_resp = self.client.get("/api/posts?q=REST&category=Technology")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.get_json()["posts"]), 1)

        # Get single post -> 200, missing post -> 404
        detail_resp = self.client.get(f"/api/posts/{post_id}")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertIn("comments", detail_resp.get_json()["post"])
        self.assertEqual(self.client.get("/api/posts/9999").status_code, 404)

        # Bob cannot update or delete Alice's post -> 403
        self.client.post("/logout")
        self._register_and_login("Bob", "bob@example.com")
        self.assertEqual(
            self.client.put(
                f"/api/posts/{post_id}",
                json={"title": "Hacked", "category": "Other", "content": "Hacked"},
            ).status_code,
            403,
        )
        self.assertEqual(self.client.delete(f"/api/posts/{post_id}").status_code, 403)

        # Alice can update and delete her post -> 200
        self.client.post("/logout")
        self.client.post("/login", data={"email": "alice@example.com", "password": "password123"})
        upd_resp = self.client.put(
            f"/api/posts/{post_id}",
            json={
                "title": "Updated API Flask",
                "category": "Technology",
                "content": "Updated body.",
            },
        )
        self.assertEqual(upd_resp.status_code, 200)
        self.assertEqual(upd_resp.get_json()["post"]["title"], "Updated API Flask")

        del_resp = self.client.delete(f"/api/posts/{post_id}")
        self.assertEqual(del_resp.status_code, 200)
        self.assertEqual(self.client.get(f"/api/posts/{post_id}").status_code, 404)

    def test_comments_api(self):
        self._register_and_login("Alice", "alice@example.com")
        post_id = self.client.post(
            "/api/posts",
            json={"title": "API Comments", "category": "Culture", "content": "Discuss."},
        ).get_json()["post"]["id"]
        self.client.post("/logout")

        # Unauthenticated comment -> 401
        self.assertEqual(
            self.client.post(f"/api/posts/{post_id}/comments", json={"content": "Hi"}).status_code,
            401,
        )

        # Authenticated comment -> 201, empty -> 400
        self._register_and_login("Bob", "bob@example.com")
        self.assertEqual(
            self.client.post(f"/api/posts/{post_id}/comments", json={"content": "  "}).status_code,
            400,
        )
        add_resp = self.client.post(
            f"/api/posts/{post_id}/comments",
            json={"content": "Nice API!"},
        )
        self.assertEqual(add_resp.status_code, 201)
        self.assertEqual(add_resp.get_json()["comment"]["author"]["username"], "Bob")

        # List comments -> 200
        list_resp = self.client.get(f"/api/posts/{post_id}/comments")
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(len(list_resp.get_json()["comments"]), 1)


if __name__ == "__main__":
    unittest.main()
