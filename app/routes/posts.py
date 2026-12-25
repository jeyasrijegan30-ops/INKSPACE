import os
import uuid
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    g,
    abort,
    session,
    jsonify,
    current_app,
)
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models.post import Post
from app.models.comment import Comment
from app.models.like import Like
from app.models.bookmark import Bookmark
from app.utils.auth import login_required

posts_bp = Blueprint("posts", __name__, url_prefix="/posts")

CATEGORIES = [
    "Technology",
    "Artificial Intelligence",
    "Data Science",
    "Programming",
    "Education",
    "Lifestyle",
    "Design",
    "Culture",
    "Business",
    "Health",
    "Travel",
    "Food",
    "Science",
    "Personal Development",
    "Other",
]


def _save_cover_image(file_storage):
    """Validate and save an uploaded cover image, returning (static_url, error)."""
    from app.utils.images import save_uploaded_image

    url, _, err = save_uploaded_image(file_storage, "covers", f"cover_{g.user.id}")
    if err and "PNG" in err:
        return None, "Cover image must be PNG, JPG, JPEG, WEBP, or GIF."
    return url, err


@posts_bp.route("/dashboard")
@login_required
def dashboard():
    """Render the logged-in user's dashboard with stats, published, drafts, pending, rejected, and saved blogs."""
    tab = request.args.get("tab", "overview")
    if tab not in {"overview", "published", "drafts", "pending", "rejected", "saved"}:
        tab = "overview"

    all_my_posts = (
        Post.query.filter_by(author_id=g.user.id)
        .order_by(Post.created_at.desc())
        .all()
    )
    published_posts = [p for p in all_my_posts if p.status == "published"]
    draft_posts = [p for p in all_my_posts if p.status == "draft"]
    pending_posts = [p for p in all_my_posts if p.status == "pending"]
    rejected_posts = [p for p in all_my_posts if p.status == "rejected"]
    saved_posts = (
        Post.query.join(Bookmark, Post.id == Bookmark.post_id)
        .filter(Bookmark.user_id == g.user.id, Post.status == "published")
        .order_by(Bookmark.created_at.desc())
        .all()
    )
    total_views = sum((p.views or 0) for p in published_posts)
    total_likes = sum(len(p.likes) for p in published_posts)

    from app.models.follow import Follow

    followers_count = Follow.query.filter_by(following_id=g.user.id).count()
    following_count = Follow.query.filter_by(follower_id=g.user.id).count()

    return render_template(
        "posts/dashboard.html",
        active_tab=tab,
        published_posts=published_posts,
        draft_posts=draft_posts,
        pending_posts=pending_posts,
        rejected_posts=rejected_posts,
        saved_posts=saved_posts,
        total_views=total_views,
        total_likes=total_likes,
        followers_count=followers_count,
        following_count=following_count,
    )


@posts_bp.route("/create", methods=["GET", "POST"])
@login_required
def create():
    """Create a new blog post or save as draft (authenticated users only)."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "").strip()
        image_url = request.form.get("image_url", "").strip() or None
        action = request.form.get("action", "publish")
        if action == "draft":
            status = "draft"
        elif action == "submit":
            status = "pending"
        else:
            status = "published"

        uploaded_url, upload_err = _save_cover_image(request.files.get("cover_image"))
        if uploaded_url:
            image_url = uploaded_url

        error = upload_err
        if error is None and (not title or len(title) > 200):
            error = "Title is required and must be under 200 characters."
        elif error is None and (not category or len(category) > 80):
            error = "Category is required."
        elif error is None and not content:
            error = "Content is required."
        elif (
            error is None
            and image_url
            and not (
                image_url.startswith("http://")
                or image_url.startswith("https://")
                or image_url.startswith("/static/uploads/covers/")
            )
        ):
            error = "Image URL must start with http:// or https://."

        if error:
            flash(error, "error")
            return (
                render_template(
                    "posts/create.html",
                    categories=CATEGORIES,
                    title=title,
                    content=content,
                    category=category,
                    image_url=image_url or "",
                ),
                400,
            )

        post = Post(
            title=title,
            content=content,
            category=category,
            image_url=image_url,
            status=status,
            author_id=g.user.id,
        )
        db.session.add(post)
        db.session.commit()

        if status == "published":
            from app.models.follow import Follow
            from app.utils.notifications import create_notification, log_user_activity

            actor_name = g.user.display_name or g.user.username
            log_user_activity(
                g.user.id,
                "publish",
                f"{actor_name} published '{post.title}'.",
                post_id=post.id,
            )
            for f in Follow.query.filter_by(following_id=g.user.id).all():
                create_notification(
                    recipient_id=f.follower_id,
                    actor_id=g.user.id,
                    notification_type="new_post",
                    message=f"{actor_name} published a new story: {post.title}",
                    post_id=post.id,
                    deduplicate=True,
                )
            db.session.commit()

        if status == "pending":
            from app.models.user import User
            from app.utils.notifications import create_notification, log_user_activity

            actor_name = g.user.display_name or g.user.username
            log_user_activity(
                g.user.id,
                "submit",
                f"{actor_name} submitted '{post.title}' for review.",
                post_id=post.id,
            )
            for admin_user in User.query.filter_by(is_admin=True, is_active=True).all():
                create_notification(
                    recipient_id=admin_user.id,
                    actor_id=g.user.id,
                    notification_type="pending_review",
                    message=f"New story submitted for review by {actor_name}: {post.title}",
                    post_id=post.id,
                    deduplicate=True,
                )
            db.session.commit()
            flash("Story submitted for admin review!", "success")
            return redirect(url_for("posts.dashboard", tab="pending"))

        flash(
            "Draft saved." if status == "draft" else "Blog post published!",
            "success",
        )
        if status == "draft":
            return redirect(url_for("posts.dashboard", tab="drafts"))
        return redirect(url_for("posts.detail", post_id=post.id))

    return render_template("posts/create.html", categories=CATEGORIES)


@posts_bp.route("/<int:post_id>")
def detail(post_id):
    """Display full blog post details and increment genuine view count."""
    post = db.get_or_404(Post, post_id)
    if post.status != "published":
        if g.get("user") is None or (g.user.id != post.author_id and not g.user.is_admin):
            abort(403)
    else:
        viewed_posts = session.get("viewed_posts", [])
        if post.id not in viewed_posts:
            post.views = (post.views or 0) + 1
            db.session.commit()
            viewed_posts.append(post.id)
            session["viewed_posts"] = viewed_posts
            session.modified = True

    user_liked = False
    user_bookmarked = False
    if g.get("user") is not None:
        user_liked = (
            Like.query.filter_by(user_id=g.user.id, post_id=post.id).first() is not None
        )
        user_bookmarked = (
            Bookmark.query.filter_by(user_id=g.user.id, post_id=post.id).first()
            is not None
        )

    related_posts = (
        Post.query.filter(
            Post.status == "published",
            Post.category == post.category,
            Post.id != post.id,
        )
        .order_by(Post.created_at.desc())
        .limit(3)
        .all()
    )

    return render_template(
        "posts/detail.html",
        post=post,
        user_liked=user_liked,
        user_bookmarked=user_bookmarked,
        related_posts=related_posts,
    )


@posts_bp.route("/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit(post_id):
    """Edit an existing blog post (owner only)."""
    post = db.get_or_404(Post, post_id)
    if post.author_id != g.user.id:
        abort(403)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "").strip()
        image_url = request.form.get("image_url", "").strip() or None
        action = request.form.get("action")
        if action == "draft":
            post.status = "draft"
        elif action == "submit":
            post.status = "pending"
            post.rejection_reason = None
        elif action == "publish":
            post.status = "published"
            post.rejection_reason = None

        uploaded_url, upload_err = _save_cover_image(request.files.get("cover_image"))
        if request.form.get("remove_cover") == "1":
            image_url = None
        elif uploaded_url:
            image_url = uploaded_url
        elif not image_url:
            image_url = post.image_url

        error = upload_err
        if error is None and (not title or len(title) > 200):
            error = "Title is required and must be under 200 characters."
        elif error is None and (not category or len(category) > 80):
            error = "Category is required."
        elif error is None and not content:
            error = "Content is required."
        elif (
            error is None
            and image_url
            and not (
                image_url.startswith("http://")
                or image_url.startswith("https://")
                or image_url.startswith("/static/uploads/covers/")
            )
        ):
            error = "Image URL must start with http:// or https://."

        if error:
            flash(error, "error")
            return (
                render_template(
                    "posts/edit.html",
                    post=post,
                    categories=CATEGORIES,
                    title=title,
                    content=content,
                    category=category,
                    image_url=image_url or "",
                ),
                400,
            )

        post.title = title
        post.content = content
        post.category = category
        post.image_url = image_url
        db.session.commit()

        flash("Blog post updated.", "success")
        return redirect(url_for("posts.detail", post_id=post.id))

    return render_template("posts/edit.html", post=post, categories=CATEGORIES)


@posts_bp.route("/<int:post_id>/delete", methods=["POST"])
@login_required
def delete(post_id):
    """Delete a blog post (owner only)."""
    post = db.get_or_404(Post, post_id)
    if post.author_id != g.user.id:
        abort(403)

    db.session.delete(post)
    db.session.commit()
    flash("Blog post deleted.", "success")
    return redirect(url_for("main.index"))


@posts_bp.route("/<int:post_id>/comments", methods=["POST"])
@login_required
def add_comment(post_id):
    """Add a comment or reply to a blog post (authenticated users only)."""
    from app.utils.notifications import create_notification

    post = db.get_or_404(Post, post_id)
    content = request.form.get("content", "").strip()
    parent_id = request.form.get("parent_id", type=int)

    if not content:
        flash("Comment cannot be empty.", "error")
        return redirect(url_for("posts.detail", post_id=post.id))
    if len(content) > 2000:
        flash("Comment must be 2000 characters or fewer.", "error")
        return redirect(url_for("posts.detail", post_id=post.id))

    parent_comment = None
    if parent_id is not None:
        parent_comment = db.session.get(Comment, parent_id)
        if parent_comment is None or parent_comment.post_id != post.id:
            parent_id = None
            parent_comment = None

    comment = Comment(
        content=content, user_id=g.user.id, post_id=post.id, parent_id=parent_id
    )
    db.session.add(comment)
    db.session.flush()

    actor_name = g.user.display_name or g.user.username
    from app.utils.notifications import log_user_activity

    log_user_activity(
        g.user.id,
        "reply" if parent_comment is not None else "comment",
        f"{actor_name} {'replied on' if parent_comment is not None else 'commented on'} '{post.title}'.",
        post_id=post.id,
    )
    if parent_comment is not None:
        create_notification(
            recipient_id=parent_comment.user_id,
            actor_id=g.user.id,
            notification_type="reply",
            message=f"{actor_name} replied to your comment on {post.title}.",
            post_id=post.id,
            comment_id=comment.id,
        )
    if post.author_id != g.user.id and (
        parent_comment is None or post.author_id != parent_comment.user_id
    ):
        create_notification(
            recipient_id=post.author_id,
            actor_id=g.user.id,
            notification_type="comment",
            message=f"{actor_name} commented on your story: {post.title}",
            post_id=post.id,
            comment_id=comment.id,
        )

    db.session.commit()
    flash("Comment added.", "success")
    return redirect(url_for("posts.detail", post_id=post.id))


@posts_bp.route("/<int:post_id>/comments/<int:comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(post_id, comment_id):
    """Delete a comment (comment author or blog post owner only)."""
    post = db.get_or_404(Post, post_id)
    comment = db.get_or_404(Comment, comment_id)

    if comment.post_id != post.id:
        abort(404)

    if g.user.id != comment.user_id and g.user.id != post.author_id:
        abort(403)

    db.session.delete(comment)
    db.session.commit()
    flash("Comment deleted.", "success")
    return redirect(url_for("posts.detail", post_id=post.id))


@posts_bp.route("/<int:post_id>/like", methods=["POST"])
@login_required
def toggle_like(post_id):
    """Toggle like/unlike on a blog post."""
    post = db.get_or_404(Post, post_id)
    existing = Like.query.filter_by(user_id=g.user.id, post_id=post.id).first()
    if existing is not None:
        db.session.delete(existing)
        liked = False
        from app.utils.notifications import log_user_activity

        actor_name = g.user.display_name or g.user.username
        log_user_activity(
            g.user.id,
            "unlike",
            f"{actor_name} unliked '{post.title}'.",
            post_id=post.id,
        )
    else:
        db.session.add(Like(user_id=g.user.id, post_id=post.id))
        liked = True
        from app.utils.notifications import create_notification, log_user_activity

        actor_name = g.user.display_name or g.user.username
        log_user_activity(
            g.user.id,
            "like",
            f"{actor_name} liked the story '{post.title}'.",
            post_id=post.id,
        )
        create_notification(
            recipient_id=post.author_id,
            actor_id=g.user.id,
            notification_type="like",
            message=f"{actor_name} liked your story: {post.title}",
            post_id=post.id,
            deduplicate=True,
        )
    db.session.commit()

    likes_count = Like.query.filter_by(post_id=post.id).count()
    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"liked": liked, "likes_count": likes_count}), 200

    return redirect(url_for("posts.detail", post_id=post.id))


@posts_bp.route("/<int:post_id>/bookmark", methods=["POST"])
@login_required
def toggle_bookmark(post_id):
    """Toggle bookmark/unbookmark on a blog post."""
    post = db.get_or_404(Post, post_id)
    existing = Bookmark.query.filter_by(user_id=g.user.id, post_id=post.id).first()
    if existing is not None:
        db.session.delete(existing)
        bookmarked = False
    else:
        db.session.add(Bookmark(user_id=g.user.id, post_id=post.id))
        bookmarked = True
    db.session.commit()

    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"bookmarked": bookmarked}), 200

    flash(
        "Story saved to your bookmarks." if bookmarked else "Removed from saved stories.",
        "success",
    )
    return redirect(url_for("posts.detail", post_id=post.id))


@posts_bp.route("/saved")
@login_required
def saved_blogs():
    """Display all bookmarked blogs belonging to the current user."""
    posts = (
        Post.query.join(Bookmark, Post.id == Bookmark.post_id)
        .filter(Bookmark.user_id == g.user.id)
        .order_by(Bookmark.created_at.desc())
        .all()
    )
    return render_template("posts/saved.html", posts=posts)


@posts_bp.route("/upload-inline-image", methods=["POST"])
@login_required
def upload_inline_image():
    """Upload an inline image for blog content."""
    from app.utils.images import save_uploaded_image

    file_storage = request.files.get("image")
    if not file_storage or not file_storage.filename:
        return jsonify({"error": "No image file provided."}), 400

    url, _, err = save_uploaded_image(file_storage, "inline", f"inline_{g.user.id}")
    if err:
        return jsonify({"error": err}), 400

    return jsonify({"url": url}), 200
