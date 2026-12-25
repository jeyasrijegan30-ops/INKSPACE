import math
from datetime import datetime, timezone
from app.extensions import db


class Post(db.Model):
    """Blog post model for INKSPACE."""

    __tablename__ = "posts"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    image_url = db.Column(db.String(500), nullable=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="published")
    rejection_reason = db.Column(db.String(300), nullable=True)
    views = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    author = db.relationship("User", backref=db.backref("posts", lazy=True))

    @property
    def reading_time(self) -> int:
        """Estimate reading time in minutes (200 words per minute)."""
        words = len((self.content or "").split())
        return max(1, math.ceil(words / 200))

    def __repr__(self) -> str:
        return f"<Post {self.id}: {self.title}>"
