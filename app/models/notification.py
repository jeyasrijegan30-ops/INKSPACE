from datetime import datetime, timezone
from app.extensions import db


class Notification(db.Model):
    """User notification model for INKSPACE."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    notification_type = db.Column(db.String(40), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=True)
    comment_id = db.Column(db.Integer, db.ForeignKey("comments.id"), nullable=True)
    message = db.Column(db.String(300), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    recipient = db.relationship(
        "User", foreign_keys=[recipient_id], backref=db.backref("notifications", lazy=True)
    )
    actor = db.relationship("User", foreign_keys=[actor_id])
    post = db.relationship(
        "Post", backref=db.backref("notifications", lazy=True, cascade="all, delete-orphan")
    )
    comment = db.relationship(
        "Comment", backref=db.backref("notifications", lazy=True, cascade="all, delete-orphan")
    )

    def __repr__(self) -> str:
        return f"<Notification {self.id} ({self.notification_type}) -> User {self.recipient_id}>"
