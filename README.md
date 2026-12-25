# INKSPACE

**Every Thought Deserves a Story.**

![Python](https://img.shields.io/badge/Python-3.x-blue)
![Flask](https://img.shields.io/badge/Flask-3.1.0-black)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0.36-red)
![Tests](https://img.shields.io/badge/Tests-35%20Passing-brightgreen)

## Table of Contents

- [About the Project](#about-the-project)
- [Key Features](#key-features)
- [User Roles](#user-roles)
- [Technology Stack](#technology-stack)
- [Project Folder Structure](#project-folder-structure)
- [Installation and Setup (Windows)](#installation-and-setup-windows)
- [Environment Variables](#environment-variables)
- [Database Setup](#database-setup)
- [Running the Application](#running-the-application)
- [Running Tests](#running-tests)
- [Deployment (Render)](#deployment-render)
- [Future Improvements](#future-improvements)
- [Author](#author)

---

## About the Project

**INKSPACE** is a full-stack editorial blogging and publishing platform built with Python, Flask, SQLAlchemy, and SQLite. It features an editorial magazine-style interface, a complete story submission and moderation workflow, independent User and Admin portals, real-time database-backed notifications, image uploads, and a JSON REST API.

---

## Key Features

### Reader & User Features
- **Authentication & Personalization:** Secure registration, login (`/login`), logout (`/logout`), password hashing via Werkzeug, and `HttpOnly` / `SameSite=Lax` session cookies.
- **Appearance Settings:** Persistent Light, Dark, and System themes; 4 accent colors (`terracotta`, `forest`, `navy`, `plum`); 3 font sizes (`small`, `medium`, `large`); and `comfortable` / `compact` reading layouts.
- **Story Discovery:** Full-text search (`q`) across title, content, and author username/display name; 15 categories; sorting (`latest`, `oldest`, `most_liked`, `most_viewed`); pagination; Featured Story, Trending Now, Recommended Stories, and Related Stories.
- **Engagement:** AJAX Like/Unlike, Bookmark & Saved Blogs (`/posts/saved`), Comments & Replies, genuine view counting, estimated reading time, and Share (Copy Link, WhatsApp, native Web Share).
- **Notifications:** Unread badge, bell dropdown, `/notifications/` page, mark read / mark all read, delete / clear all, and click-to-read navigation.

### Author Features
- **Advanced Blog Editor:** Create, edit, delete, save drafts, submit for admin review (`pending`), live preview, cover image upload/preview/replace/remove, and multiple inline image uploads (`/posts/upload-inline-image`).
- **Personal Dashboard:** `/posts/dashboard` displaying personal statistics (Published, Drafts, Views, Likes, Followers, Following) and tabbed management (`My Blogs`, `Published`, `Pending`, `Rejected`, `Drafts`, `Saved`).
- **Author Portfolio & Follow System:** Public author profiles (`/author/<username>`), Follow/Unfollow, Followers & Following lists, and Explore Authors (`/authors`).

### Admin Features
- **Independent Admin Portal:** Dedicated `/admin/login` and `/admin/logout` using an isolated `session["admin_id"]` so Admin and User sessions can coexist in the same browser.
- **Moderation & Management:** Platform overview, Pending Submissions approval/rejection (with optional rejection reason), User management (activate/deactivate, grant/revoke admin), Category management (add, rename, safe delete), Comment moderation, Platform Analytics, and `AuditLog`.
- **Admin Activity Monitoring:** Dedicated Admin Notification Bell and `/admin/activities` page tracking user likes, comments, replies, follows, submissions, and publications.

### REST API & SEO
- **JSON API (`/api`):** `/api/health`, `/api/posts` (with search, category, sort, pagination), `/api/posts/<id>`, `/api/posts/<id>/like`, `/api/posts/<id>/bookmark`, and `/api/posts/<id>/comments`.
- **SEO & Pages:** Open Graph & canonical metadata, `/sitemap.xml`, `/robots.txt`, `/about`, `/contact` (saved to `contact_messages`), `/privacy`, `/terms`, and branded `403`/`404`/`500` error pages.

---

## User Roles

| Role | Capabilities |
|---|---|
| **Normal User** | Browse, search, like, bookmark, comment/reply, follow authors, manage personal profile/settings, submit stories for review. |
| **Author** | All Normal User capabilities plus managing drafts, pending/rejected/published stories, cover/inline images, and personal analytics in `/posts/dashboard`. |
| **Admin** | Independent login at `/admin/login`; full access to `/admin/` overview, user/role management, story approval/rejection, category/comment moderation, analytics, activity logs, and platform announcements. |

---

## Technology Stack

- **Backend:** Python, Flask (`3.1.0`), Flask-SQLAlchemy (`3.1.1`), SQLAlchemy (`2.0.36`), Werkzeug (`3.1.3`), Gunicorn (`23.0.0`)
- **Database:** SQLite (default local) / PostgreSQL-compatible via `DATABASE_URL`
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Jinja2 Templates

---

## Project Folder Structure

```text
INKSPACE/
├── app/
│   ├── __init__.py          # Application factory, error handlers, migrations
│   ├── extensions.py        # SQLAlchemy db instance
│   ├── api/                 # REST API blueprint (/api/*)
│   ├── models/              # User, Post, Comment, Like, Bookmark, Follow, Notification, Category, AuditLog, ActivityLog, ContactMessage
│   ├── routes/              # main.py, auth.py, posts.py, notifications.py, admin.py
│   ├── static/              # css/style.css, js/main.js, uploads/
│   ├── templates/           # base.html, index.html, admin/, auth/, errors/, notifications/, pages/, posts/
│   └── utils/               # auth.py, images.py, notifications.py
├── tests/                   # 35 automated unit & integration tests
├── config.py                # App configuration from environment variables
├── render.yaml              # Render deployment blueprint
├── requirements.txt         # Python dependencies
├── run.py                   # Local development server entry point
├── seed.py                  # Idempotent sample blog & demo author seeder
├── wsgi.py                  # Production WSGI entry point
└── .env.example             # Sample environment variables
```

---

## Installation and Setup (Windows)

```powershell
git clone https://github.com/jeyasrijegan30-ops/INKSPACE.git
cd INKSPACE
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## Environment Variables

Copy `.env.example` to `.env` and configure values as needed:

```ini
SECRET_KEY=change-this-to-a-long-random-secret
DATABASE_URL=sqlite:///inkspace.db
CONTACT_EMAIL=hello.inkspace@gmail.com
CONTACT_PHONE=
CONTACT_ADDRESS=Coimbatore, Tamil Nadu, India
CONTACT_HOURS=Monday – Saturday | 9:00 AM – 6:00 PM
SOCIAL_INSTAGRAM=
SOCIAL_LINKEDIN=
SOCIAL_FACEBOOK=
SOCIAL_YOUTUBE=
```

---

## Database Setup

SQLAlchemy automatically creates all tables and runs safe column migrations on startup via `create_app()`. To populate sample categories and 45 sample blog posts across 15 categories:

```powershell
python seed.py
```

---

## Running the Application

```powershell
python run.py
```

Open `http://127.0.0.1:5000` in your browser (Admin Portal: `http://127.0.0.1:5000/admin/login`).

---

## Running Tests

```powershell
python -m unittest discover -s tests -v
```

All **35 tests** pass across `tests/test_*.py`.

---

## Deployment (Render)

`render.yaml` and `wsgi.py` are included for Render deployment:

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn wsgi:app`
- **Environment Variables:** Set `SECRET_KEY` and `DATABASE_URL` in the Render dashboard.

---

## Future Improvements

- *(Planned)* Persistent cloud object storage (e.g., S3/Cloudinary) for uploaded avatars, banners, and blog images.
- *(Planned)* Automated email notifications for password resets and story moderation updates.

---

## Author

**Jeyasri J**
