from datetime import datetime, timezone
from app.extensions import db


class ActivityLog(db.Model):
    """Platform-wide user activity log for Admin monitoring."""

    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    activity_type = db.Column(db.String(40), nullable=False, index=True)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=True)
    target_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    message = db.Column(db.String(300), nullable=False)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    actor = db.relationship("User", foreign_keys=[actor_id])
    target_user = db.relationship("User", foreign_keys=[target_user_id])
    post = db.relationship(
        "Post", backref=db.backref("activity_logs", lazy=True, cascade="all, delete-orphan")
    )

    def __repr__(self) -> str:
        return f"<ActivityLog {self.activity_type} by {self.actor_id}>"
