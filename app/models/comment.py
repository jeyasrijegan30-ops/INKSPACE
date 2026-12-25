from datetime import datetime, timezone
from app.extensions import db


class Comment(db.Model):
    """Comment model for INKSPACE blog posts."""

    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("posts.id"), nullable=False)
    parent_id = db.Column(db.Integer, db.ForeignKey("comments.id"), nullable=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )

    author = db.relationship("User", backref=db.backref("comments", lazy=True))
    post = db.relationship(
        "Post",
        backref=db.backref(
            "comments",
            lazy=True,
            order_by="Comment.created_at.asc()",
            cascade="all, delete-orphan",
        ),
    )

    def __repr__(self) -> str:
        return f"<Comment {self.id} on Post {self.post_id}>"
