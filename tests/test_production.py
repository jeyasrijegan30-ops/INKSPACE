import os
import tempfile
import unittest

from app import create_app
from app.extensions import db
from config import Config


class ProductionReadinessTestCase(unittest.TestCase):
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

    def test_branded_404_and_api_404(self):
        web_404 = self.client.get("/nonexistent-page-xyz")
        self.assertEqual(web_404.status_code, 404)
        self.assertIn(b"Page Not Found", web_404.data)

        api_404 = self.client.get("/api/nonexistent-endpoint")
        self.assertEqual(api_404.status_code, 404)
        self.assertEqual(api_404.get_json(), {"error": "Not found."})

    def test_wsgi_entrypoint_importable(self):
        import wsgi

        self.assertIsNotNone(wsgi.app)


if __name__ == "__main__":
    unittest.main()

    def test_sitemap_xml_and_robots_txt(self):
        sm = self.client.get("/sitemap.xml")
        self.assertEqual(sm.status_code, 200)
        self.assertIn(b"<urlset", sm.data)

        rb = self.client.get("/robots.txt")
        self.assertEqual(rb.status_code, 200)
        self.assertIn(b"Disallow: /admin/", rb.data)
        self.assertIn(b"Sitemap:", rb.data)
