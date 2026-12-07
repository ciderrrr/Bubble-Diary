import os
import secrets
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, abort, g, redirect, render_template, request, session, url_for

from . import auth, db, diary, manage, reports, validation


def create_app(test_config=None):
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("BUBBLE_SECRET_KEY") or secrets.token_hex(32),
        DB_HOST=os.environ.get("BUBBLE_DB_HOST", "127.0.0.1"),
        DB_PORT=int(os.environ.get("BUBBLE_DB_PORT", "3307")),
        DB_NAME=os.environ.get("BUBBLE_DB_NAME", "bubble_diary"),
        DB_USER=os.environ.get("BUBBLE_DB_USER", "bubble_app"),
        DB_PASSWORD=os.environ.get("MYSQL_PASSWORD", ""),
        ADMIN_USERNAME=os.environ.get("BUBBLE_ADMIN_USERNAME", ""),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("BUBBLE_SECURE_COOKIE") == "1",
        MAX_CONTENT_LENGTH=64 * 1024 * 1024,
        MAX_FORM_MEMORY_SIZE=64 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    app.extensions["bubble_tickets"] = diary.CreateTickets()
    app.teardown_appcontext(db.close)
    app.cli.add_command(auth.migrate_passwords)
    app.add_template_filter(validation.color_ink)

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            expected = session.get("csrf", "")
            supplied = request.form.get("csrf_token", "")
            if not expected or not secrets.compare_digest(expected.encode(), supplied.encode()):
                abort(400, "This form has expired. Reload the page and try again.")

    @app.context_processor
    def page_context():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        return {"csrf_token": session["csrf"]}

    for blueprint in (auth.bp, diary.bp, manage.bp, reports.bp):
        app.register_blueprint(blueprint)

    @app.get("/")
    def home():
        return redirect(url_for("diary.dashboard" if g.user else "auth.login"))

    @app.after_request
    def prevent_cached_private_pages(response):
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(409)
    @app.errorhandler(413)
    def request_error(error):
        return render_template("error.html", title=error.name, message=error.description), error.code

    @app.errorhandler(mysql.connector.Error)
    def database_error(error):
        app.logger.warning("MySQL operation failed (errno=%s)", error.errno)
        if error.errno in (1205, 1213):
            return render_template(
                "error.html", title="Please retry",
                message="Another save is in progress. Reopen the form and try again.",
            ), 409
        if error.errno in (1040, 1044, 1045, 1049, 2002, 2003, 2006, 2013, 2055):
            return render_template(
                "error.html", title="Database unavailable",
                message="Bubble Diary could not reach the database. Try again in a moment.",
            ), 503
        return render_template(
            "error.html", title="Could not complete the request",
            message="Try again, or check the application log if the problem persists.",
        ), 500

    return app
