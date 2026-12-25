from flask import Blueprint, render_template, request, redirect, url_for, flash, g, session
from app.extensions import db
from app.models.user import User
from app.models.post import Post
from app.models.comment import Comment
from app.models.like import Like
from app.models.category import Category
from app.models.audit_log import AuditLog
from app.utils.auth import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _log_action(action: str, target_type: str, target_id: int = None, details: str = ""):
    log = AuditLog(
        admin_id=g.admin_user.id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details=details[:300] if details else None,
    )
    db.session.add(log)


@admin_bp.route("/")
@admin_required
def overview():
    """Admin dashboard overview with platform stats and recent activity."""
    total_users = User.query.count()
    total_published = Post.query.filter_by(status="published").count()
    total_drafts = Post.query.filter_by(status="draft").count()
    total_pending = Post.query.filter_by(status="pending").count()
    total_rejected = Post.query.filter_by(status="rejected").count()
    total_comments = Comment.query.count()
    total_views = db.session.query(db.func.coalesce(db.func.sum(Post.views), 0)).scalar()
    total_likes = Like.query.count()

    pending_posts = (
        Post.query.filter_by(status="pending")
        .order_by(Post.created_at.desc())
        .limit(10)
        .all()
    )
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    recent_posts = (
        Post.query.filter_by(status="published")
        .order_by(Post.created_at.desc())
        .limit(5)
        .all()
    )
    audit_logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(10).all()

    return render_template(
        "admin/overview.html",
        total_users=total_users,
        total_published=total_published,
        total_drafts=total_drafts,
        total_pending=total_pending,
        total_rejected=total_rejected,
        total_comments=total_comments,
        total_views=total_views,
        total_likes=total_likes,
        pending_posts=pending_posts,
        recent_users=recent_users,
        recent_posts=recent_posts,
        audit_logs=audit_logs,
    )


@admin_bp.route("/users")
@admin_required
def users():
    """List, search, and filter registered users."""
    q = request.args.get("q", "").strip()
    role = request.args.get("role", "all")
    status = request.args.get("status", "all")

    query = User.query
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            db.or_(
                User.username.ilike(pattern),
                User.display_name.ilike(pattern),
                User.email.ilike(pattern),
            )
        )
    if role == "admin":
        query = query.filter(User.is_admin.is_(True))
    elif role == "user":
        query = query.filter(User.is_admin.is_(False))

    if status == "active":
        query = query.filter(User.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(User.is_active.is_(False))

    user_list = query.order_by(User.created_at.desc()).all()
    return render_template(
        "admin/users.html", users=user_list, q=q, role=role, status=status
    )


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_user_active(user_id):
    """Activate or deactivate a user account."""
    target = db.get_or_404(User, user_id)
    if target.id == g.admin_user.id:
        flash("You cannot deactivate your own account.", "error")
        return redirect(url_for("admin.users"))

    target.is_active = not target.is_active
    action = "activate_user" if target.is_active else "deactivate_user"
    _log_action(action, "user", target.id, f"User @{target.username}")
    db.session.commit()
    flash(
        f"User @{target.username} {'activated' if target.is_active else 'deactivated'}.",
        "success",
    )
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/toggle-admin", methods=["POST"])
@admin_required
def toggle_user_admin(user_id):
    """Grant or revoke admin privileges."""
    target = db.get_or_404(User, user_id)
    if target.id == g.admin_user.id:
        flash("You cannot change your own admin privileges.", "error")
        return redirect(url_for("admin.users"))

    target.is_admin = not target.is_admin
    action = "grant_admin" if target.is_admin else "revoke_admin"
    _log_action(action, "user", target.id, f"User @{target.username}")
    db.session.commit()
    flash(
        f"Admin privileges {'granted to' if target.is_admin else 'revoked from'} @{target.username}.",
        "success",
    )
    return redirect(url_for("admin.users"))


@admin_bp.route("/posts")
@admin_required
def posts():
    """List and filter all blog posts."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "all")

    query = Post.query
    if q:
        pattern = f"%{q}%"
        query = query.join(User, Post.author_id == User.id).filter(
            db.or_(Post.title.ilike(pattern), User.username.ilike(pattern))
        )
    if category:
        query = query.filter(Post.category == category)
    if status in {"published", "draft", "pending", "rejected"}:
        query = query.filter(Post.status == status)

    post_list = query.order_by(Post.created_at.desc()).all()
    categories = Category.query.order_by(Category.name.asc()).all()
    return render_template(
        "admin/posts.html",
        posts=post_list,
        categories=categories,
        q=q,
        selected_category=category,
        status=status,
    )


@admin_bp.route("/posts/<int:post_id>/delete", methods=["POST"])
@admin_required
def delete_post(post_id):
    """Delete a blog post as an administrator."""
    post = db.get_or_404(Post, post_id)
    title = post.title
    _log_action("delete_post", "post", post.id, f"Deleted '{title}'")
    db.session.delete(post)
    db.session.commit()
    flash(f"Blog '{title}' deleted.", "success")
    return redirect(url_for("admin.posts"))


@admin_bp.route("/categories")
@admin_required
def categories():
    """List all categories with post counts."""
    cats = Category.query.order_by(Category.name.asc()).all()
    counts = {
        c.id: Post.query.filter_by(category=c.name).count() for c in cats
    }
    return render_template("admin/categories.html", categories=cats, counts=counts)


@admin_bp.route("/categories/add", methods=["POST"])
@admin_required
def add_category():
    """Add a new category."""
    name = request.form.get("name", "").strip()
    if not name or len(name) > 80:
        flash("Category name must be between 1 and 80 characters.", "error")
        return redirect(url_for("admin.categories"))
    if Category.query.filter(db.func.lower(Category.name) == name.lower()).first():
        flash("Category already exists.", "error")
        return redirect(url_for("admin.categories"))

    cat = Category(name=name)
    db.session.add(cat)
    db.session.flush()
    _log_action("add_category", "category", cat.id, f"Added '{name}'")
    db.session.commit()
    flash(f"Category '{name}' added.", "success")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/categories/<int:cat_id>/edit", methods=["POST"])
@admin_required
def edit_category(cat_id):
    """Rename a category and update associated posts."""
    cat = db.get_or_404(Category, cat_id)
    new_name = request.form.get("name", "").strip()
    if not new_name or len(new_name) > 80:
        flash("Category name must be between 1 and 80 characters.", "error")
        return redirect(url_for("admin.categories"))
    dup = Category.query.filter(
        db.func.lower(Category.name) == new_name.lower(), Category.id != cat.id
    ).first()
    if dup is not None:
        flash("Another category with this name already exists.", "error")
        return redirect(url_for("admin.categories"))

    old_name = cat.name
    cat.name = new_name
    Post.query.filter_by(category=old_name).update({"category": new_name})
    _log_action("edit_category", "category", cat.id, f"'{old_name}' -> '{new_name}'")
    db.session.commit()
    flash(f"Category renamed to '{new_name}'.", "success")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/categories/<int:cat_id>/delete", methods=["POST"])
@admin_required
def delete_category(cat_id):
    """Safely delete an unused category."""
    cat = db.get_or_404(Category, cat_id)
    in_use = Post.query.filter_by(category=cat.name).count()
    if in_use > 0:
        flash(
            f"Cannot delete '{cat.name}' because {in_use} blog(s) use it.", "error"
        )
        return redirect(url_for("admin.categories"))

    name = cat.name
    _log_action("delete_category", "category", cat.id, f"Deleted '{name}'")
    db.session.delete(cat)
    db.session.commit()
    flash(f"Category '{name}' deleted.", "success")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/comments")
@admin_required
def comments():
    """List and search comments for moderation."""
    q = request.args.get("q", "").strip()
    query = Comment.query
    if q:
        pattern = f"%{q}%"
        query = query.join(User, Comment.user_id == User.id).filter(
            db.or_(Comment.content.ilike(pattern), User.username.ilike(pattern))
        )
    comment_list = query.order_by(Comment.created_at.desc()).all()
    return render_template("admin/comments.html", comments=comment_list, q=q)


@admin_bp.route("/comments/<int:comment_id>/delete", methods=["POST"])
@admin_required
def delete_comment(comment_id):
    """Delete a comment as an administrator."""
    comment = db.get_or_404(Comment, comment_id)
    _log_action("delete_comment", "comment", comment.id, f"On post {comment.post_id}")
    db.session.delete(comment)
    db.session.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("admin.comments"))


@admin_bp.route("/analytics")
@admin_required
def analytics():
    """Display platform analytics."""
    most_viewed = (
        Post.query.filter_by(status="published")
        .order_by(Post.views.desc())
        .limit(5)
        .all()
    )
    most_liked = (
        Post.query.filter_by(status="published")
        .outerjoin(Like, Post.id == Like.post_id)
        .group_by(Post.id)
        .order_by(db.func.count(Like.id).desc())
        .limit(5)
        .all()
    )
    active_authors = (
        db.session.query(User, db.func.count(Post.id).label("post_count"))
        .join(Post, User.id == Post.author_id)
        .filter(Post.status == "published")
        .group_by(User.id)
        .order_by(db.desc("post_count"))
        .limit(5)
        .all()
    )
    category_dist = (
        db.session.query(Post.category, db.func.count(Post.id))
        .filter(Post.status == "published")
        .group_by(Post.category)
        .order_by(db.func.count(Post.id).desc())
        .all()
    )

    return render_template(
        "admin/analytics.html",
        most_viewed=most_viewed,
        most_liked=most_liked,
        active_authors=active_authors,
        category_dist=category_dist,
    )


@admin_bp.route("/announce", methods=["POST"])
@admin_required
def send_announcement():
    """Send an important announcement notification to all active users."""
    from app.utils.notifications import create_notification

    message = request.form.get("message", "").strip()
    if not message or len(message) > 300:
        flash("Announcement must be between 1 and 300 characters.", "error")
        return redirect(url_for("admin.overview"))

    for user in User.query.filter_by(is_active=True).all():
        create_notification(
            recipient_id=user.id,
            actor_id=g.admin_user.id,
            notification_type="announcement",
            message=message,
        )
    _log_action("send_announcement", "system", None, message)
    db.session.commit()
    flash("Announcement sent to all active users.", "success")
    return redirect(url_for("admin.overview"))


@admin_bp.route("/posts/<int:post_id>/approve", methods=["POST"])
@admin_required
def approve_post(post_id):
    """Approve and publish a pending blog submission."""
    from app.utils.notifications import create_notification

    post = db.get_or_404(Post, post_id)
    post.status = "published"
    post.rejection_reason = None
    _log_action("approve_post", "post", post.id, f"Approved '{post.title}'")
    create_notification(
        recipient_id=post.author_id,
        actor_id=g.admin_user.id,
        notification_type="admin_approved",
        message=f"Your story '{post.title}' was approved and published!",
        post_id=post.id,
        deduplicate=True,
    )
    db.session.commit()
    flash(f"Story '{post.title}' approved and published.", "success")
    return redirect(url_for("admin.posts", status="pending"))


@admin_bp.route("/posts/<int:post_id>/reject", methods=["POST"])
@admin_required
def reject_post(post_id):
    """Reject a pending blog submission with an optional reason."""
    from app.utils.notifications import create_notification

    post = db.get_or_404(Post, post_id)
    reason = request.form.get("reason", "").strip()[:300]
    post.status = "rejected"
    post.rejection_reason = reason or None
    _log_action("reject_post", "post", post.id, f"Rejected '{post.title}': {reason}")
    msg = f"Your story '{post.title}' was not approved."
    if reason:
        msg += f" Reason: {reason}"
    create_notification(
        recipient_id=post.author_id,
        actor_id=g.admin_user.id,
        notification_type="admin_rejected",
        message=msg,
        post_id=post.id,
    )
    db.session.commit()
    flash(f"Story '{post.title}' rejected.", "success")
    return redirect(url_for("admin.posts", status="pending"))


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Dedicated Admin Login page (independent of normal user session)."""
    if g.get("admin_user") is not None:
        return redirect(url_for("admin.overview"))

    if request.method == "POST":
        identifier = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not identifier or not password:
            flash("Email/username and password are required.", "error")
            return render_template("admin/login.html", email=identifier), 400

        user = User.query.filter(
            db.or_(User.email == identifier.lower(), User.username == identifier)
        ).first()
        if user is None or not user.check_password(password):
            flash("Invalid admin credentials.", "error")
            return render_template("admin/login.html", email=identifier), 401
        if not user.is_active:
            flash("This account has been deactivated.", "error")
            return render_template("admin/login.html", email=identifier), 403
        if not user.is_admin:
            flash("Admin privileges are required to sign in here.", "error")
            return render_template("admin/login.html", email=identifier), 403

        session["admin_id"] = user.id
        flash(f"Welcome to Admin Panel, {user.username}.", "success")
        return redirect(url_for("admin.overview"))

    return render_template("admin/login.html")


@admin_bp.route("/logout", methods=["POST"])
def logout():
    """Clear only the admin session, preserving any normal user session."""
    session.pop("admin_id", None)
    flash("You have been logged out of the Admin Panel.", "success")
    return redirect(url_for("admin.login"))


@admin_bp.route("/activities")
@admin_required
def activities():
    """Display Recent User Activities with type and date filters."""
    from app.models.activity_log import ActivityLog

    activity_type = request.args.get("type", "").strip()
    date_str = request.args.get("date", "").strip()

    query = ActivityLog.query
    if activity_type:
        query = query.filter(ActivityLog.activity_type == activity_type)
    if date_str:
        query = query.filter(db.func.date(ActivityLog.created_at) == date_str)

    logs = query.order_by(ActivityLog.created_at.desc()).limit(100).all()
    unread_count = ActivityLog.query.filter_by(is_read=False).count()
    return render_template(
        "admin/activities.html",
        activities=logs,
        unread_count=unread_count,
        selected_type=activity_type,
        selected_date=date_str,
    )


@admin_bp.route("/activities/<int:activity_id>/open")
@admin_required
def open_activity(activity_id):
    """Mark an activity as read and redirect to its target story or profile."""
    from app.models.activity_log import ActivityLog

    entry = db.get_or_404(ActivityLog, activity_id)
    if not entry.is_read:
        entry.is_read = True
        db.session.commit()

    if entry.post_id:
        return redirect(url_for("posts.detail", post_id=entry.post_id))
    if entry.target_user:
        return redirect(url_for("auth.author_profile", username=entry.target_user.username))
    return redirect(url_for("auth.author_profile", username=entry.actor.username))


@admin_bp.route("/activities/read-all", methods=["POST"])
@admin_required
def mark_all_activities_read():
    """Mark all admin activity notifications as read."""
    from app.models.activity_log import ActivityLog

    ActivityLog.query.filter_by(is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All user activities marked as read.", "success")
    return redirect(url_for("admin.activities"))
