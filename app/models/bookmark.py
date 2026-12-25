from datetime import datetime, timezone
from app.extensions import db


class Bookmark(db.Model):
    """Bookmark model associating a user with a saved blog post."""

    __tablename__ = "bookmarks"
    __table_args__ = (
        db.UniqueConstraint("user_id", "post_id", name="uq_user_post_bookmark"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    user = db.relationship("User", backref=db.backref("bookmarks", lazy=True))
    post = db.relationship(
        "Post",
        backref=db.backref("bookmarks", lazy=True, cascade="all, delete-orphan"),
    )

    def __repr__(self) -> str:
        return f"<Bookmark user={self.user_id} post={self.post_id}>"
