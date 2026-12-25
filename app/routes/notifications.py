from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    g,
    abort,
    request,
    jsonify,
    current_app,
)
from app.extensions import db
from app.models.notification import Notification
from app.utils.auth import login_required

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.route("/")
@login_required
def index():
    """Display all notifications for the logged-in user."""
    notifications = (
        Notification.query.filter_by(recipient_id=g.user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return render_template("notifications/index.html", notifications=notifications)


@notifications_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id):
    """Mark a single notification as read (recipient only)."""
    notif = db.get_or_404(Notification, notif_id)
    if notif.recipient_id != g.user.id:
        abort(403)

    notif.is_read = True
    db.session.commit()

    unread_count = Notification.query.filter_by(
        recipient_id=g.user.id, is_read=False
    ).count()
    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"is_read": True, "unread_count": unread_count}), 200

    return redirect(url_for("notifications.index"))


@notifications_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    """Mark all notifications for the logged-in user as read."""
    Notification.query.filter_by(recipient_id=g.user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()

    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"unread_count": 0}), 200

    flash("All notifications marked as read.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/<int:notif_id>/delete", methods=["POST"])
@login_required
def delete_notification(notif_id):
    """Delete a single notification (recipient only)."""
    notif = db.get_or_404(Notification, notif_id)
    if notif.recipient_id != g.user.id:
        abort(403)

    db.session.delete(notif)
    db.session.commit()

    unread_count = Notification.query.filter_by(
        recipient_id=g.user.id, is_read=False
    ).count()
    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"deleted": True, "unread_count": unread_count}), 200

    flash("Notification deleted.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/clear", methods=["POST"])
@login_required
def clear_all():
    """Delete all notifications for the logged-in user."""
    Notification.query.filter_by(recipient_id=g.user.id).delete()
    db.session.commit()
    flash("All notifications cleared.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/dev-seed", methods=["POST"])
@login_required
def dev_seed_notifications():
    """Development-only endpoint to generate sample notifications without duplicates."""
    if not (current_app.debug or current_app.testing):
        abort(403)

    import random
    from app.models.user import User
    from app.models.post import Post
    from app.utils.notifications import create_notification

    actors = User.query.filter(User.id != g.user.id).all()
    if not actors:
        flash("No other users available to generate sample notifications.", "error")
        return redirect(url_for("notifications.index"))

    posts = Post.query.filter_by(status="published").all()
    random.shuffle(actors)
    random.shuffle(posts)

    def _pick_post(index):
        if not posts:
            return None, "your story"
        p = posts[index % len(posts)]
        return p.id, p.title

    p0_id, p0_title = _pick_post(0)
    p1_id, p1_title = _pick_post(1)
    p2_id, p2_title = _pick_post(2)
    p3_id, p3_title = _pick_post(3)
    p4_id, p4_title = _pick_post(4)

    samples = [
        ("like", p0_id, f"{actors[0 % len(actors)].display_name or actors[0 % len(actors)].username} liked your story: {p0_title}"),
        ("comment", p1_id, f"{actors[1 % len(actors)].display_name or actors[1 % len(actors)].username} commented on {p1_title}"),
        ("follow", None, f"{actors[2 % len(actors)].display_name or actors[2 % len(actors)].username} started following you."),
        ("reply", p2_id, f"{actors[3 % len(actors)].display_name or actors[3 % len(actors)].username} replied to your comment on {p2_title}."),
        ("admin_approved", p3_id, f"Your story '{p3_title}' was approved by admin."),
        ("milestone", p4_id, f"Your story '{p4_title}' reached a new view milestone!"),
    ]

    created = 0
    for idx, (ntype, pid, msg) in enumerate(samples):
        actor = actors[idx % len(actors)]
        notif = create_notification(
            recipient_id=g.user.id,
            actor_id=actor.id,
            notification_type=ntype,
            message=msg,
            post_id=pid,
            deduplicate=True,
        )
        if notif is not None:
            created += 1

    db.session.commit()
    flash(f"Generated {created} sample notification(s).", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/<int:notif_id>/open")
@login_required
def open_notification(notif_id):
    """Mark a notification as read and redirect to its target story, comment, or profile."""
    notif = db.get_or_404(Notification, notif_id)
    if notif.recipient_id != g.user.id:
        abort(403)

    if not notif.is_read:
        notif.is_read = True
        db.session.commit()

    if notif.notification_type == "pending_review":
        return redirect(url_for("admin.posts", status="pending"))
    if notif.notification_type == "admin_rejected":
        return redirect(url_for("posts.dashboard", tab="rejected"))
    if notif.post_id and notif.comment_id:
        return redirect(
            url_for("posts.detail", post_id=notif.post_id, _anchor=f"comment-{notif.comment_id}")
        )
    if notif.post_id:
        return redirect(url_for("posts.detail", post_id=notif.post_id))
    return redirect(url_for("auth.author_profile", username=notif.actor.username))
