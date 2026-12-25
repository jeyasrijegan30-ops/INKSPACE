from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    """User account model for INKSPACE."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    # Personal profile fields
    display_name = db.Column(db.String(100), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    website_url = db.Column(db.String(300), nullable=True)
    avatar_filename = db.Column(db.String(255), nullable=True)
    cover_filename = db.Column(db.String(255), nullable=True)

    # Appearance preferences
    theme_preference = db.Column(db.String(20), nullable=False, default="light")
    accent_color = db.Column(db.String(20), nullable=False, default="terracotta")
    font_size = db.Column(db.String(20), nullable=False, default="medium")
    reading_layout = db.Column(db.String(20), nullable=False, default="comfortable")

    def set_password(self, password: str) -> None:
        """Hash and store the user's password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plain-text password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.email})>"
