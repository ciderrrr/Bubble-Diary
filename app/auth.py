from functools import wraps
import hmac

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, session, url_for
from mysql.connector import IntegrityError

from . import db, validation as v


bp = Blueprint("auth", __name__)
hasher = PasswordHasher()


def password_matches(stored, supplied):
    # Previously generated Argon2id values exceed the maximum password length.
    if len(stored) <= v.MAX_PASSWORD_LENGTH:
        return hmac.compare_digest(stored.encode(), supplied.encode())
    try:
        return hasher.verify(stored, supplied)
    except (VerificationError, InvalidHashError):
        return False


def password_stamp(stored):
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    return hmac.new(key, stored.encode(), "sha256").hexdigest()


def set_login(user_id, stored):
    session.clear()
    session["user_id"] = user_id
    session["password_stamp"] = password_stamp(stored)


@bp.before_app_request
def load_user():
    g.user = None
    g.is_admin = False
    if request.endpoint == "static" or "user_id" not in session:
        return
    user = db.one(
        """SELECT u.user_id, u.username, u.nickname, u.email, u.password_hash, u.created_at,
                  s.theme_color, s.default_view, s.default_sort
           FROM Users AS u LEFT JOIN User_Settings AS s ON s.user_id = u.user_id
           WHERE u.user_id = %s""",
        (session["user_id"],),
    )
    if user and session.get("password_stamp") == password_stamp(user.pop("password_hash")):
        g.user = user
        g.is_admin = user["username"].casefold() == current_app.config["ADMIN_USERNAME"].casefold()
    else:
        session.clear()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not g.user:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not g.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapper


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("diary.dashboard"))
    error = None
    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")
        if len(identifier) <= 254 and len(password) <= v.MAX_PASSWORD_LENGTH:
            if "@" in identifier:
                user = db.one(
                    "SELECT user_id, password_hash FROM Users WHERE email = %s", (identifier,)
                )
            else:
                user = db.one(
                    "SELECT user_id, password_hash FROM Users WHERE username = %s", (identifier,)
                )
            if user and password_matches(user["password_hash"], password):
                count, _ = db.execute(
                    """UPDATE Users SET last_login_at = UTC_TIMESTAMP(6), password_hash = %s
                       WHERE user_id = %s AND CAST(password_hash AS BINARY) = CAST(%s AS BINARY)""",
                    (password, user["user_id"], user["password_hash"]),
                )
                if count:
                    set_login(user["user_id"], password)
                    return redirect(url_for("diary.dashboard"))

        error = "Username, email or password is incorrect."
    return render_template("login.html", error=error), 401 if error else 200


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("diary.dashboard"))
    error = None
    status = 200
    if request.method == "POST":
        try:
            username = v.username(request.form.get("username", ""))
            nickname = v.text_field(request.form.get("nickname", ""), "Nickname", 45)
            email = v.email(request.form.get("email", ""))
            password = v.password(request.form.get("password", ""), request.form.get("confirmation", ""))
            with db.atomic():
                _, user_id = db.execute(
                    "INSERT INTO Users (username, nickname, email, password_hash) VALUES (%s, %s, %s, %s)",
                    (username, nickname, email, password),
                )
                db.execute("INSERT INTO User_Settings (user_id) VALUES (%s)", (user_id,))
                db.insert_many(
                    "INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (%s, %s, %s)",
                    [(user_id, label, color) for label, color in v.DEFAULT_TAGS],
                )
            set_login(user_id, password)
            flash("Your diary is ready.", "success")
            return redirect(url_for("diary.dashboard"))
        except v.ValidationError as exc:
            error, status = str(exc), 400
        except IntegrityError as exc:
            if exc.errno != 1062:
                raise
            error, status = "That username or email is already registered.", 409
    return render_template("register.html", error=error), status


@bp.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/account", methods=["GET", "POST"])
@login_required
def account():
    error = None
    status = 200
    if request.method == "POST":
        try:
            nickname = v.text_field(request.form.get("nickname", ""), "Nickname", 45)
            email = v.email(request.form.get("email", ""))
            db.execute(
                "UPDATE Users SET nickname = %s, email = %s WHERE user_id = %s",
                (nickname, email, g.user["user_id"]),
            )
            flash("Profile saved.", "success")
            return redirect(url_for("auth.account"))
        except v.ValidationError as exc:
            error, status = str(exc), 400
        except IntegrityError as exc:
            if exc.errno != 1062:
                raise
            error, status = "That email is already registered.", 409
    return render_template("account.html", error=error), status


def lock_verified_account(password):
    user = db.one(
        "SELECT password_hash FROM Users WHERE user_id = %s FOR UPDATE", (g.user["user_id"],)
    )
    if not user or len(password) > v.MAX_PASSWORD_LENGTH or not password_matches(user["password_hash"], password):
        raise v.ValidationError("Your current password is incorrect.")


@bp.post("/account/password")
@login_required
def change_password():
    try:
        password = v.password(request.form.get("password", ""), request.form.get("confirmation", ""))
        with db.atomic():
            lock_verified_account(request.form.get("current_password", ""))
            db.execute(
                "UPDATE Users SET password_hash = %s WHERE user_id = %s",
                (password, g.user["user_id"]),
            )
    except v.ValidationError as exc:
        return render_template("account.html", error=str(exc)), 400
    set_login(g.user["user_id"], password)
    flash("Password changed.", "success")
    return redirect(url_for("auth.account"))


@bp.post("/account/delete")
@login_required
def delete_account():
    try:
        if request.form.get("confirmation") != "delete":
            raise v.ValidationError("Confirm account deletion first.")
        with db.atomic():
            lock_verified_account(request.form.get("current_password", ""))
            db.execute("DELETE FROM Users WHERE user_id = %s", (g.user["user_id"],))
    except v.ValidationError as exc:
        return render_template("account.html", error=str(exc)), 400
    session.clear()
    flash("Account deleted.", "success")
    return redirect(url_for("auth.login"))
