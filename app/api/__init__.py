from functools import wraps
from flask import Blueprint, jsonify, request, g
from app.extensions import db
from app.models.post import Post
from app.models.comment import Comment
from app.models.like import Like
from app.models.bookmark import Bookmark
from app.models.user import User

api_bp = Blueprint("api", __name__)


def api_login_required(view):
    """Require an authenticated session for API write endpoints."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.get("user") is None:
            return jsonify({"error": "Authentication required."}), 401
        return view(*args, **kwargs)

    return wrapped_view


def _serialize_author(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "display_name": user.display_name or user.username,
    }


def _serialize_comment(comment: Comment) -> dict:
    return {
        "id": comment.id,
        "content": comment.content,
        "post_id": comment.post_id,
        "created_at": comment.created_at.isoformat(),
        "author": _serialize_author(comment.author),
    }


def _serialize_post(post: Post, include_comments: bool = False) -> dict:
    data = {
        "id": post.id,
        "title": post.title,
        "content": post.content,
        "category": post.category,
        "image_url": post.image_url,
        "status": post.status,
        "views": post.views or 0,
        "likes_count": len(post.likes),
        "reading_time": post.reading_time,
        "created_at": post.created_at.isoformat(),
        "updated_at": post.updated_at.isoformat(),
        "author": _serialize_author(post.author),
    }
    if include_comments:
        data["comments"] = [_serialize_comment(c) for c in post.comments]
    return data


@api_bp.route("/health", methods=["GET"])
def health_check():
    """Return API status."""
    return jsonify({"status": "ok", "app": "INKSPACE"}), 200


@api_bp.route("/posts", methods=["GET"])
def list_posts():
    """Return blog posts with optional search (q), category, sort, and pagination."""
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "latest").strip()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 9, type=int)
    if page < 1:
        page = 1
    if per_page < 1 or per_page > 50:
        per_page = 9

    query = Post.query.filter(Post.status == "published")
    if q:
        pattern = f"%{q}%"
        query = query.join(User, Post.author_id == User.id).filter(
            db.or_(
                Post.title.ilike(pattern),
                Post.content.ilike(pattern),
                User.username.ilike(pattern),
                User.display_name.ilike(pattern),
            )
        )
    if category:
        query = query.filter(Post.category == category)

    if sort == "oldest":
        query = query.order_by(Post.created_at.asc())
    elif sort == "most_viewed":
        query = query.order_by(Post.views.desc(), Post.created_at.desc())
    elif sort == "most_liked":
        query = (
            query.outerjoin(Like, Post.id == Like.post_id)
            .group_by(Post.id)
            .order_by(db.func.count(Like.id).desc(), Post.created_at.desc())
        )
    else:
        query = query.order_by(Post.created_at.desc())

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    return (
        jsonify(
            {
                "posts": [_serialize_post(p) for p in pagination.items],
                "page": pagination.page,
                "pages": pagination.pages,
                "total": pagination.total,
            }
        ),
        200,
    )


@api_bp.route("/posts/<int:post_id>", methods=["GET"])
def get_post(post_id):
    """Return a single blog post with author info and comments."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404
    if post.status == "draft" and (g.get("user") is None or g.user.id != post.author_id):
        return jsonify({"error": "You do not have permission to view this draft."}), 403
    return jsonify({"post": _serialize_post(post, include_comments=True)}), 200


@api_bp.route("/posts", methods=["POST"])
@api_login_required
def create_post():
    """Create a new blog post (authenticated users only)."""
    payload = request.get_json(silent=True) or {}
    title = str(payload.get("title", "")).strip()
    content = str(payload.get("content", "")).strip()
    category = str(payload.get("category", "")).strip()
    image_url = payload.get("image_url")
    if isinstance(image_url, str):
        image_url = image_url.strip() or None

    if not title or len(title) > 200:
        return jsonify({"error": "Title is required and must be under 200 characters."}), 400
    if not category or len(category) > 80:
        return jsonify({"error": "Category is required."}), 400
    if not content:
        return jsonify({"error": "Content is required."}), 400
    if image_url and not (
        image_url.startswith("http://")
        or image_url.startswith("https://")
        or image_url.startswith("/static/uploads/covers/")
    ):
        return jsonify({"error": "Image URL must start with http:// or https://."}), 400

    post = Post(
        title=title,
        content=content,
        category=category,
        image_url=image_url,
        author_id=g.user.id,
    )
    db.session.add(post)
    db.session.commit()
    return jsonify({"post": _serialize_post(post)}), 201


@api_bp.route("/posts/<int:post_id>", methods=["PUT"])
@api_login_required
def update_post(post_id):
    """Update an existing blog post (owner only)."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404
    if post.author_id != g.user.id:
        return jsonify({"error": "You do not have permission to edit this post."}), 403

    payload = request.get_json(silent=True) or {}
    title = str(payload.get("title", "")).strip()
    content = str(payload.get("content", "")).strip()
    category = str(payload.get("category", "")).strip()
    image_url = payload.get("image_url")
    if isinstance(image_url, str):
        image_url = image_url.strip() or None

    if not title or len(title) > 200:
        return jsonify({"error": "Title is required and must be under 200 characters."}), 400
    if not category or len(category) > 80:
        return jsonify({"error": "Category is required."}), 400
    if not content:
        return jsonify({"error": "Content is required."}), 400
    if image_url and not (
        image_url.startswith("http://")
        or image_url.startswith("https://")
        or image_url.startswith("/static/uploads/covers/")
    ):
        return jsonify({"error": "Image URL must start with http:// or https://."}), 400

    post.title = title
    post.content = content
    post.category = category
    post.image_url = image_url
    db.session.commit()
    return jsonify({"post": _serialize_post(post)}), 200


@api_bp.route("/posts/<int:post_id>", methods=["DELETE"])
@api_login_required
def delete_post(post_id):
    """Delete a blog post (owner only)."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404
    if post.author_id != g.user.id:
        return jsonify({"error": "You do not have permission to delete this post."}), 403

    db.session.delete(post)
    db.session.commit()
    return jsonify({"message": "Post deleted."}), 200


@api_bp.route("/posts/<int:post_id>/comments", methods=["GET"])
def list_comments(post_id):
    """Return comments for a blog post."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404
    return jsonify({"comments": [_serialize_comment(c) for c in post.comments]}), 200


@api_bp.route("/posts/<int:post_id>/comments", methods=["POST"])
@api_login_required
def add_comment(post_id):
    """Add a comment to a blog post (authenticated users only)."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404

    payload = request.get_json(silent=True) or {}
    content = str(payload.get("content", "")).strip()
    if not content:
        return jsonify({"error": "Comment content is required."}), 400
    if len(content) > 2000:
        return jsonify({"error": "Comment must be 2000 characters or fewer."}), 400

    comment = Comment(content=content, user_id=g.user.id, post_id=post.id)
    db.session.add(comment)
    db.session.commit()
    return jsonify({"comment": _serialize_comment(comment)}), 201


@api_bp.route("/posts/<int:post_id>/like", methods=["POST"])
@api_login_required
def toggle_like_api(post_id):
    """Toggle like on a post for the authenticated user."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404

    existing = Like.query.filter_by(user_id=g.user.id, post_id=post.id).first()
    if existing is not None:
        db.session.delete(existing)
        liked = False
    else:
        db.session.add(Like(user_id=g.user.id, post_id=post.id))
        liked = True
    db.session.commit()

    likes_count = Like.query.filter_by(post_id=post.id).count()
    return jsonify({"liked": liked, "likes_count": likes_count}), 200


@api_bp.route("/posts/<int:post_id>/bookmark", methods=["POST"])
@api_login_required
def toggle_bookmark_api(post_id):
    """Toggle bookmark on a post for the authenticated user."""
    post = db.session.get(Post, post_id)
    if post is None:
        return jsonify({"error": "Post not found."}), 404

    existing = Bookmark.query.filter_by(user_id=g.user.id, post_id=post.id).first()
    if existing is not None:
        db.session.delete(existing)
        bookmarked = False
    else:
        db.session.add(Bookmark(user_id=g.user.id, post_id=post.id))
        bookmarked = True
    db.session.commit()
    return jsonify({"bookmarked": bookmarked}), 200
