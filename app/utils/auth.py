from functools import wraps
from flask import g, redirect, url_for, flash, abort, request


def login_required(view):
    """Decorator to protect routes that require an authenticated user."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.get("user") is None:
            flash("Please log in to access this page.", "error")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    """Decorator to protect routes that require an active admin session."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        admin_user = g.get("admin_user")
        if admin_user is None:
            if g.get("user") is not None and not g.user.is_admin:
                abort(403)
            flash("Please sign in as an administrator.", "error")
            return redirect(url_for("admin.login"))
        if not admin_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view
