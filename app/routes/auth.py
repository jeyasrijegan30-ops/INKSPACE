import os
import re
import uuid
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    g,
    current_app,
)
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models.user import User
from app.models.post import Post
from app.utils.auth import login_required

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Handle user registration."""
    if g.get("user") is not None:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        error = None
        if not username or len(username) < 2 or len(username) > 80:
            error = "Username must be between 2 and 80 characters."
        elif not email or not EMAIL_REGEX.match(email):
            error = "Please enter a valid email address."
        elif not password or len(password) < 6:
            error = "Password must be at least 6 characters long."
        elif password != confirm_password:
            error = "Passwords do not match."
        elif User.query.filter_by(email=email).first() is not None:
            error = "An account with this email already exists."

        if error is not None:
            flash(error, "error")
            return render_template("auth/register.html", username=username, email=email), 400

        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Handle user login."""
    if g.get("user") is not None:
        return redirect(url_for("main.index"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.", "error")
            return render_template("auth/login.html", email=email), 400

        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "error")
            return render_template("auth/login.html", email=email), 401
        if not user.is_active:
            flash("Your account has been deactivated.", "error")
            return render_template("auth/login.html", email=email), 403

        session["user_id"] = user.id
        flash(f"Welcome back, {user.username}!", "success")
        next_url = request.args.get("next", "")
        if next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(url_for("main.index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear only the normal user session, preserving any admin session."""
    session.pop("user_id", None)
    session.pop("viewed_posts", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile")
@login_required
def profile():
    """Display the logged-in user's profile and published blogs."""
    from app.models.follow import Follow

    user_posts = (
        Post.query.filter_by(author_id=g.user.id)
        .order_by(Post.created_at.desc())
        .all()
    )
    followers_count = Follow.query.filter_by(following_id=g.user.id).count()
    following_count = Follow.query.filter_by(follower_id=g.user.id).count()
    return render_template(
        "auth/profile.html",
        user=g.user,
        posts=user_posts,
        followers_count=followers_count,
        following_count=following_count,
    )


@auth_bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    """Allow the logged-in user to update their own username and email."""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()

        error = None
        if not username or len(username) < 2 or len(username) > 80:
            error = "Username must be between 2 and 80 characters."
        elif not email or not EMAIL_REGEX.match(email):
            error = "Please enter a valid email address."
        elif User.query.filter(User.email == email, User.id != g.user.id).first() is not None:
            error = "An account with this email already exists."
        elif User.query.filter(User.username == username, User.id != g.user.id).first() is not None:
            error = "This username is already taken."

        if error is not None:
            flash(error, "error")
            return (
                render_template("auth/edit_profile.html", username=username, email=email),
                400,
            )

        g.user.username = username
        g.user.email = email
        db.session.commit()

        flash("Profile updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template(
        "auth/edit_profile.html", username=g.user.username, email=g.user.email
    )


ALLOWED_AVATAR_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
VALID_THEMES = {"light", "dark", "system"}
VALID_ACCENTS = {"terracotta", "forest", "navy", "plum"}
VALID_FONT_SIZES = {"small", "medium", "large"}
VALID_LAYOUTS = {"comfortable", "compact"}


def _allowed_avatar(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_AVATAR_EXTENSIONS


@auth_bp.route("/settings")
@login_required
def settings():
    """Render the tabbed user settings page (Profile, Appearance, Account)."""
    tab = request.args.get("tab", "profile")
    if tab not in {"profile", "appearance", "account"}:
        tab = "profile"
    edit_mode = request.args.get("edit") == "1"
    return render_template(
        "auth/settings.html", active_tab=tab, edit_mode=edit_mode, user=g.user
    )


@auth_bp.route("/settings/profile", methods=["POST"])
@login_required
def update_profile_settings():
    """Update personal profile fields and optional avatar image."""
    display_name = request.form.get("display_name", "").strip()
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    bio = request.form.get("bio", "").strip()
    website_url = request.form.get("website_url", "").strip()

    error = None
    if not username or len(username) < 2 or len(username) > 80:
        error = "Username must be between 2 and 80 characters."
    elif len(display_name) > 100:
        error = "Display name must be under 100 characters."
    elif not email or not EMAIL_REGEX.match(email):
        error = "Please enter a valid email address."
    elif len(bio) > 500:
        error = "Bio must be under 500 characters."
    elif website_url and not (
        website_url.startswith("http://") or website_url.startswith("https://")
    ):
        error = "Website URL must start with http:// or https://."
    elif User.query.filter(User.email == email, User.id != g.user.id).first() is not None:
        error = "An account with this email already exists."
    elif User.query.filter(User.username == username, User.id != g.user.id).first() is not None:
        error = "This username is already taken."

    avatar_file = request.files.get("avatar")
    cover_file = request.files.get("cover_image")
    remove_avatar = request.form.get("remove_avatar") == "1"
    remove_cover = request.form.get("remove_cover") == "1"

    from app.utils.images import save_uploaded_image, delete_uploaded_image

    new_avatar_name = None
    new_cover_name = None
    if error is None and avatar_file and avatar_file.filename:
        _, new_avatar_name, avatar_err = save_uploaded_image(
            avatar_file, "avatars", f"user_{g.user.id}"
        )
        if avatar_err:
            error = "Avatar must be a PNG, JPG, JPEG, WEBP, or GIF image." if "PNG" in avatar_err else avatar_err

    if error is None and cover_file and cover_file.filename:
        _, new_cover_name, cover_err = save_uploaded_image(
            cover_file, "profile_covers", f"cover_{g.user.id}"
        )
        if cover_err:
            error = cover_err

    if error is not None:
        if new_avatar_name:
            delete_uploaded_image("avatars", new_avatar_name)
        if new_cover_name:
            delete_uploaded_image("profile_covers", new_cover_name)
        flash(error, "error")
        return redirect(url_for("auth.settings", tab="profile", edit="1"))

    if remove_avatar and g.user.avatar_filename:
        delete_uploaded_image("avatars", g.user.avatar_filename)
        g.user.avatar_filename = None
    if new_avatar_name:
        if g.user.avatar_filename:
            delete_uploaded_image("avatars", g.user.avatar_filename)
        g.user.avatar_filename = new_avatar_name

    if remove_cover and g.user.cover_filename:
        delete_uploaded_image("profile_covers", g.user.cover_filename)
        g.user.cover_filename = None
    if new_cover_name:
        if g.user.cover_filename:
            delete_uploaded_image("profile_covers", g.user.cover_filename)
        g.user.cover_filename = new_cover_name

    g.user.display_name = display_name or None
    g.user.username = username
    g.user.email = email
    g.user.bio = bio or None
    g.user.website_url = website_url or None
    db.session.commit()

    flash("Profile settings saved.", "success")
    return redirect(url_for("auth.settings", tab="profile"))


@auth_bp.route("/settings/appearance", methods=["POST"])
@login_required
def update_appearance_settings():
    """Update theme, accent color, font size, and reading layout preferences."""
    theme = request.form.get("theme_preference", "light")
    accent = request.form.get("accent_color", "terracotta")
    font_size = request.form.get("font_size", "medium")
    layout = request.form.get("reading_layout", "comfortable")

    if (
        theme not in VALID_THEMES
        or accent not in VALID_ACCENTS
        or font_size not in VALID_FONT_SIZES
        or layout not in VALID_LAYOUTS
    ):
        flash("Invalid appearance preference selected.", "error")
        return redirect(url_for("auth.settings", tab="appearance"))

    g.user.theme_preference = theme
    g.user.accent_color = accent
    g.user.font_size = font_size
    g.user.reading_layout = layout
    db.session.commit()

    flash("Appearance preferences saved.", "success")
    return redirect(url_for("auth.settings", tab="appearance"))


@auth_bp.route("/settings/account/password", methods=["POST"])
@login_required
def change_password():
    """Change user password after verifying current password."""
    current_password = request.form.get("current_password", "")
    new_password = request.form.get("new_password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not g.user.check_password(current_password):
        flash("Current password is incorrect.", "error")
        return redirect(url_for("auth.settings", tab="account"))

    if not new_password or len(new_password) < 6:
        flash("New password must be at least 6 characters long.", "error")
        return redirect(url_for("auth.settings", tab="account"))

    if new_password != confirm_password:
        flash("New passwords do not match.", "error")
        return redirect(url_for("auth.settings", tab="account"))

    g.user.set_password(new_password)
    db.session.commit()
    flash("Password updated successfully.", "success")
    return redirect(url_for("auth.settings", tab="account"))


@auth_bp.route("/author/<username>")
def author_profile(username):
    """Display an author's public profile and published stories."""
    author = User.query.filter_by(username=username).first_or_404()
    posts = (
        Post.query.filter_by(author_id=author.id, status="published")
        .order_by(Post.created_at.desc())
        .all()
    )
    total_views = sum((p.views or 0) for p in posts)
    total_likes = sum(len(p.likes) for p in posts)

    from app.models.follow import Follow

    is_following = False
    if g.get("user") is not None and g.user.id != author.id:
        is_following = (
            Follow.query.filter_by(follower_id=g.user.id, following_id=author.id).first()
            is not None
        )
    followers_count = Follow.query.filter_by(following_id=author.id).count()
    following_count = Follow.query.filter_by(follower_id=author.id).count()

    return render_template(
        "auth/author_profile.html",
        author=author,
        posts=posts,
        total_views=total_views,
        total_likes=total_likes,
        is_following=is_following,
        followers_count=followers_count,
        following_count=following_count,
    )


@auth_bp.route("/author/<username>/follow", methods=["POST"])
@login_required
def toggle_follow(username):
    """Follow or unfollow an author."""
    from app.models.follow import Follow
    from app.utils.notifications import create_notification, log_user_activity

    author = User.query.filter_by(username=username).first_or_404()
    if author.id == g.user.id:
        flash("You cannot follow yourself.", "error")
        return redirect(url_for("auth.author_profile", username=username))

    existing = Follow.query.filter_by(
        follower_id=g.user.id, following_id=author.id
    ).first()
    actor_name = g.user.display_name or g.user.username
    target_name = author.display_name or author.username
    if existing is not None:
        db.session.delete(existing)
        log_user_activity(
            g.user.id,
            "unfollow",
            f"{actor_name} unfollowed {target_name}.",
            target_user_id=author.id,
        )
        flash(f"Unfollowed {target_name}.", "success")
    else:
        db.session.add(Follow(follower_id=g.user.id, following_id=author.id))
        log_user_activity(
            g.user.id,
            "follow",
            f"{actor_name} started following {target_name}.",
            target_user_id=author.id,
        )
        create_notification(
            recipient_id=author.id,
            actor_id=g.user.id,
            notification_type="follow",
            message=f"{actor_name} started following you.",
            deduplicate=True,
        )
        flash(f"You are now following {target_name}.", "success")

    db.session.commit()
    return redirect(url_for("auth.author_profile", username=username))


@auth_bp.route("/author/<username>/followers")
def author_followers(username):
    """Display an author's followers list."""
    from app.models.follow import Follow

    author = User.query.filter_by(username=username).first_or_404()
    users = [
        f.follower
        for f in Follow.query.filter_by(following_id=author.id)
        .order_by(Follow.created_at.desc())
        .all()
    ]
    return render_template(
        "auth/follow_list.html",
        author=author,
        users=users,
        list_type="Followers",
    )


@auth_bp.route("/author/<username>/following")
def author_following(username):
    """Display who an author is following."""
    from app.models.follow import Follow

    author = User.query.filter_by(username=username).first_or_404()
    users = [
        f.following
        for f in Follow.query.filter_by(follower_id=author.id)
        .order_by(Follow.created_at.desc())
        .all()
    ]
    return render_template(
        "auth/follow_list.html",
        author=author,
        users=users,
        list_type="Following",
    )


@auth_bp.route("/authors")
def explore_authors():
    """Explore authors ordered by follower count, with search."""
    from app.models.follow import Follow

    q = request.args.get("q", "").strip()
    query = (
        db.session.query(
            User, db.func.count(Follow.id).label("follower_count")
        )
        .outerjoin(Follow, User.id == Follow.following_id)
        .filter(User.is_active.is_(True))
    )
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            db.or_(
                User.username.ilike(pattern),
                User.display_name.ilike(pattern),
                User.bio.ilike(pattern),
            )
        )

    authors = (
        query.group_by(User.id)
        .order_by(db.desc("follower_count"), User.username.asc())
        .all()
    )
    return render_template("auth/authors.html", authors=authors, q=q)
