from app.extensions import db
from app.models.notification import Notification


def create_notification(
    recipient_id: int,
    actor_id: int,
    notification_type: str,
    message: str,
    post_id: int = None,
    comment_id: int = None,
    deduplicate: bool = False,
):
    """Create a notification unless the actor is the recipient or a duplicate exists."""
    if recipient_id == actor_id:
        return None

    if deduplicate:
        existing = Notification.query.filter_by(
            recipient_id=recipient_id,
            actor_id=actor_id,
            notification_type=notification_type,
            post_id=post_id,
        ).first()
        if existing is not None:
            return None

    notif = Notification(
        recipient_id=recipient_id,
        actor_id=actor_id,
        notification_type=notification_type,
        post_id=post_id,
        comment_id=comment_id,
        message=message,
    )
    db.session.add(notif)
    return notif


def log_user_activity(
    actor_id: int,
    activity_type: str,
    message: str,
    post_id: int = None,
    target_user_id: int = None,
):
    """Record a user activity event for Admin monitoring."""
    from app.models.activity_log import ActivityLog

    entry = ActivityLog(
        actor_id=actor_id,
        activity_type=activity_type,
        message=message[:300],
        post_id=post_id,
        target_user_id=target_user_id,
    )
    db.session.add(entry)
    return entry
