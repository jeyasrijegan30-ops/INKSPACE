import os
from flask import Flask, g, session
from config import Config
from app.extensions import db


def create_app(config_class=Config):
    """Application factory for INKSPACE."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize extensions
    db.init_app(app)

    # Import models so SQLAlchemy registers tables
    from app import models  # noqa: F401
    from app.models.user import User

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            user = db.session.get(User, user_id)
            if user is not None and not user.is_active:
                session.pop("user_id", None)
                g.user = None
            else:
                g.user = user

        admin_id = session.get("admin_id")
        if admin_id is None:
            g.admin_user = None
        else:
            admin_user = db.session.get(User, admin_id)
            if admin_user is not None and admin_user.is_active and admin_user.is_admin:
                g.admin_user = admin_user
            else:
                session.pop("admin_id", None)
                g.admin_user = None

    @app.context_processor
    def inject_current_user():
        user = g.get("user")
        admin_user = g.get("admin_user")
        admin_unread = 0
        recent_admin_activities = []
        if admin_user is not None:
            from app.models.activity_log import ActivityLog

            admin_unread = ActivityLog.query.filter_by(is_read=False).count()
            recent_admin_activities = (
                ActivityLog.query.order_by(ActivityLog.created_at.desc())
                .limit(5)
                .all()
            )

        if user is None:
            return {
                "current_user": None,
                "current_admin": admin_user,
                "admin_unread_activities_count": admin_unread,
                "recent_admin_activities": recent_admin_activities,
                "unread_notifications_count": 0,
                "recent_notifications": [],
            }
        from app.models.notification import Notification

        unread_count = Notification.query.filter_by(
            recipient_id=user.id, is_read=False
        ).count()
        recent = (
            Notification.query.filter_by(recipient_id=user.id)
            .order_by(Notification.created_at.desc())
            .limit(5)
            .all()
        )
        return {
            "current_user": user,
            "current_admin": admin_user,
            "admin_unread_activities_count": admin_unread,
            "recent_admin_activities": recent_admin_activities,
            "unread_notifications_count": unread_count,
            "recent_notifications": recent,
        }

    # Register blueprints
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.posts import posts_bp
    from app.routes.notifications import notifications_bp
    from app.routes.admin import admin_bp
    from app.api import api_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(posts_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    from flask import jsonify, render_template, request

    @app.errorhandler(403)
    def forbidden(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Forbidden."}), 403
        return render_template("errors/error.html", code=403, title="Access Denied", message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Not found."}), 404
        return render_template("errors/error.html", code=404, title="Page Not Found", message="The story or page you are looking for does not exist."), 404

    @app.errorhandler(500)
    def server_error(e):
        if request.path.startswith("/api/"):
            return jsonify({"error": "Internal server error."}), 500
        return render_template("errors/error.html", code=500, title="Something Went Wrong", message="An unexpected error occurred. Please try again later."), 500

    # Create database tables and safely add any new columns for existing DBs
    with app.app_context():
        db.create_all()
        _ensure_user_columns()
        _seed_default_categories()

    register_cli_commands(app)

    return app


def _ensure_user_columns():
    """Safely add new User columns to existing SQLite databases without data loss."""
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)
    if "users" not in inspector.get_table_names():
        return

    existing = {col["name"] for col in inspector.get_columns("users")}
    migrations = [
        ("display_name", "VARCHAR(100)"),
        ("bio", "TEXT"),
        ("website_url", "VARCHAR(300)"),
        ("avatar_filename", "VARCHAR(255)"),
        ("cover_filename", "VARCHAR(255)"),
        ("theme_preference", "VARCHAR(20) NOT NULL DEFAULT 'light'"),
        ("accent_color", "VARCHAR(20) NOT NULL DEFAULT 'terracotta'"),
        ("font_size", "VARCHAR(20) NOT NULL DEFAULT 'medium'"),
        ("reading_layout", "VARCHAR(20) NOT NULL DEFAULT 'comfortable'"),
        ("is_admin", "BOOLEAN NOT NULL DEFAULT 0"),
        ("is_active", "BOOLEAN NOT NULL DEFAULT 1"),
    ]
    for col_name, col_def in migrations:
        if col_name not in existing:
            db.session.execute(text(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}"))

    if "posts" in inspector.get_table_names():
        post_cols = {col["name"] for col in inspector.get_columns("posts")}
        if "views" not in post_cols:
            db.session.execute(
                text("ALTER TABLE posts ADD COLUMN views INTEGER NOT NULL DEFAULT 0")
            )
        if "status" not in post_cols:
            db.session.execute(
                text("ALTER TABLE posts ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'published'")
            )
        if "rejection_reason" not in post_cols:
            db.session.execute(
                text("ALTER TABLE posts ADD COLUMN rejection_reason VARCHAR(300)")
            )
    if "comments" in inspector.get_table_names():
        comment_cols = {col["name"] for col in inspector.get_columns("comments")}
        if "parent_id" not in comment_cols:
            db.session.execute(
                text("ALTER TABLE comments ADD COLUMN parent_id INTEGER REFERENCES comments(id)")
            )
    db.session.commit()


def _seed_default_categories():
    """Ensure default categories exist in the categories table."""
    from app.models.category import Category
    from app.routes.posts import CATEGORIES

    if Category.query.count() == 0:
        for name in CATEGORIES:
            db.session.add(Category(name=name))
        db.session.commit()


def register_cli_commands(app):
    """Register secure CLI commands for one-time admin provisioning."""
    import click
    from app.models.user import User

    @app.cli.command("create-admin")
    def create_admin_command():
        """Create or promote the initial admin account using environment variables."""
        username = os.environ.get("ADMIN_USERNAME", "").strip()
        email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
        password = os.environ.get("ADMIN_PASSWORD", "")

        if not username or not email or not password:
            click.echo(
                "Error: Set ADMIN_USERNAME, ADMIN_EMAIL, and ADMIN_PASSWORD environment variables."
            )
            raise SystemExit(1)

        user = User.query.filter(
            db.or_(User.email == email, User.username == username)
        ).first()
        if user is None:
            user = User(username=username, email=email, is_admin=True, is_active=True)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            click.echo(f"Created admin account: {user.username}")
        else:
            user.is_admin = True
            user.is_active = True
            user.set_password(password)
            db.session.commit()
            click.echo(f"Updated existing account to admin: {user.username}")
