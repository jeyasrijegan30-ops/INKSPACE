from flask import Blueprint, render_template, request
from sqlalchemy.orm import joinedload
from app.extensions import db
from app.models.post import Post
from app.models.user import User
from app.models.like import Like
from app.routes.posts import CATEGORIES

main_bp = Blueprint("main", __name__)

POSTS_PER_PAGE = 9


@main_bp.route("/")
def index():
    """Render the home page with search, category filtering, sorting, and pagination."""
    q = request.args.get("q", "").strip()
    selected_category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "latest").strip()
    if sort not in {"latest", "oldest", "most_liked", "most_viewed"}:
        sort = "latest"
    page = request.args.get("page", 1, type=int)
    if page < 1:
        page = 1

    query = Post.query.options(joinedload(Post.author)).filter(Post.status == "published")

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

    if selected_category:
        query = query.filter(Post.category == selected_category)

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

    pagination = query.paginate(page=page, per_page=POSTS_PER_PAGE, error_out=False)

    featured_post = None
    trending_posts = []
    popular_authors = []
    recommended_posts = []
    if not q and not selected_category and page == 1 and sort == "latest":
        featured_post = (
            Post.query.filter_by(status="published")
            .order_by(Post.views.desc(), Post.created_at.desc())
            .first()
        )
        trending_posts = (
            Post.query.filter_by(status="published")
            .order_by(Post.views.desc(), Post.created_at.desc())
            .limit(3)
            .all()
        )
        recommended_posts = (
            Post.query.filter_by(status="published")
            .outerjoin(Like, Post.id == Like.post_id)
            .group_by(Post.id)
            .order_by(db.func.count(Like.id).desc(), Post.created_at.desc())
            .limit(3)
            .all()
        )
        from app.models.follow import Follow

        popular_authors = (
            db.session.query(User, db.func.count(Follow.id).label("fc"))
            .outerjoin(Follow, User.id == Follow.following_id)
            .filter(User.is_active.is_(True))
            .group_by(User.id)
            .order_by(db.desc("fc"), User.username.asc())
            .limit(4)
            .all()
        )

    return render_template(
        "index.html",
        posts=pagination.items,
        pagination=pagination,
        featured_post=featured_post,
        trending_posts=trending_posts,
        popular_authors=popular_authors,
        recommended_posts=recommended_posts,
        q=q,
        selected_category=selected_category,
        sort=sort,
        categories=CATEGORIES,
    )


@main_bp.route("/about")
def about():
    """Render the About Us page."""
    return render_template("pages/about.html")


@main_bp.route("/contact", methods=["GET", "POST"])
def contact():
    """Render and handle the Contact Us form."""
    import re
    from flask import flash, redirect, url_for
    from app.models.contact_message import ContactMessage

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        error = None
        if not name or len(name) > 100:
            error = "Name is required and must be under 100 characters."
        elif not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            error = "Please enter a valid email address."
        elif not subject or len(subject) > 200:
            error = "Subject is required and must be under 200 characters."
        elif not message:
            error = "Message is required."

        if error:
            flash(error, "error")
            return (
                render_template(
                    "pages/contact.html",
                    name=name,
                    email=email,
                    subject=subject,
                    message=message,
                ),
                400,
            )

        msg = ContactMessage(name=name, email=email, subject=subject, message=message)
        db.session.add(msg)
        db.session.commit()
        flash("Thank you! Your message has been received.", "success")
        return redirect(url_for("main.contact"))

    return render_template("pages/contact.html")


@main_bp.route("/privacy")
def privacy():
    """Render the Privacy Policy page."""
    return render_template("pages/privacy.html")


@main_bp.route("/terms")
def terms():
    """Render the Terms and Conditions page."""
    return render_template("pages/terms.html")


@main_bp.route("/sitemap.xml")
def sitemap():
    """Generate XML sitemap for public pages and published stories."""
    from flask import Response, url_for

    urls = [
        url_for("main.index", _external=True),
        url_for("main.about", _external=True),
        url_for("main.contact", _external=True),
        url_for("main.privacy", _external=True),
        url_for("main.terms", _external=True),
        url_for("auth.explore_authors", _external=True),
    ]
    for p in Post.query.filter_by(status="published").order_by(Post.created_at.desc()).all():
        urls.append(url_for("posts.detail", post_id=p.id, _external=True))

    xml_items = "".join(f"<url><loc>{u}</loc></url>" for u in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{xml_items}</urlset>'
    return Response(xml, mimetype="application/xml")


@main_bp.route("/robots.txt")
def robots_txt():
    """Serve robots.txt for search engine crawlers."""
    from flask import Response, url_for

    sitemap_url = url_for("main.sitemap", _external=True)
    body = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "Disallow: /posts/dashboard\n"
        f"Sitemap: {sitemap_url}\n"
    )
    return Response(body, mimetype="text/plain")


@main_bp.route("/healthz")
def healthz():
    """Render health-check endpoint."""
    return {"status": "ok"}, 200
