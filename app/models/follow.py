from datetime import datetime, timezone
from app.extensions import db


class Follow(db.Model):
    """Follow relationship between users."""

    __tablename__ = "follows"
    __table_args__ = (
        db.UniqueConstraint("follower_id", "following_id", name="uq_follower_following"),
    )

    id = db.Column(db.Integer, primary_key=True)
    follower_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    following_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    follower = db.relationship(
        "User", foreign_keys=[follower_id], backref=db.backref("following", lazy=True)
    )
    following = db.relationship(
        "User", foreign_keys=[following_id], backref=db.backref("followers", lazy=True)
    )

    def __repr__(self) -> str:
        return f"<Follow {self.follower_id} -> {self.following_id}>"
