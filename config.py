import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Base configuration for the INKSPACE application."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    _db_url = os.environ.get(
        "DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'inkspace.db')}"
    )
    if _db_url.startswith("postgres://"):
        _db_url = _db_url.replace("postgres://", "postgresql://", 1)
    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    CONTACT_EMAIL = os.environ.get("CONTACT_EMAIL", "hello.inkspace@gmail.com")
    CONTACT_PHONE = os.environ.get("CONTACT_PHONE", "")
    CONTACT_ADDRESS = os.environ.get("CONTACT_ADDRESS", "Coimbatore, Tamil Nadu, India")
    CONTACT_HOURS = os.environ.get(
        "CONTACT_HOURS", "Monday – Saturday | 9:00 AM – 6:00 PM"
    )
    CONTACT_DESCRIPTION = os.environ.get(
        "CONTACT_DESCRIPTION",
        "Have a story idea, question, feedback or collaboration proposal? We'd love to hear from you. Reach out to us through our contact form or email.",
    )
