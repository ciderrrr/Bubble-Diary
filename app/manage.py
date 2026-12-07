from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from mysql.connector import IntegrityError

from . import db, validation as v
from .auth import admin_required, login_required
from .diary import NEXT_VERSION, user_id


bp = Blueprint("manage", __name__)


@bp.get("/tags")
@login_required
def tags():
    tags = db.rows(
        """SELECT tag_id, tag_name, tag_color, bubble_count
           FROM vw_tag_statistics WHERE user_id = %s ORDER BY tag_name""",
        (user_id(),),
    )
    return render_template("tags.html", tags=tags)


def owned_tag(tag_id, lock=False):
    sql = "SELECT tag_id, tag_name, tag_color FROM Tags WHERE user_id = %s AND tag_id = %s"
    if lock:
        sql += " FOR UPDATE"
    tag = db.one(sql, (user_id(), tag_id))
    if not tag:
        abort(404)
    return tag


def touch_bubbles_with_tag(tag_id):
    db.execute(
        f"""UPDATE Bubbles AS b
            JOIN Bubble_Tags AS bt ON bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id
            SET b.updated_at = {NEXT_VERSION}
            WHERE bt.user_id = %s AND bt.tag_id = %s""",
        (user_id(), tag_id),
    )


@bp.route("/tags/new", methods=["GET", "POST"])
@bp.route("/tags/<int:tag_id>", methods=["GET", "POST"])
@login_required
def tag_form(tag_id=None):
    tag = owned_tag(tag_id) if tag_id is not None else None
    error = None
    status = 200
    if request.method == "POST":
        try:
            name = v.text_field(request.form.get("name", ""), "Tag name", 45)
            color = v.color(request.form.get("color", ""))
            if tag is None:
                db.execute(
                    "INSERT INTO Tags (user_id, tag_name, tag_color) VALUES (%s, %s, %s)",
                    (user_id(), name, color),
                )
            else:
                with db.atomic():
                    owned_tag(tag_id, lock=True)
                    count, _ = db.execute(
                        "UPDATE Tags SET tag_name = %s, tag_color = %s WHERE user_id = %s AND tag_id = %s",
                        (name, color, user_id(), tag_id),
                    )
                    if count:
                        touch_bubbles_with_tag(tag_id)
            flash("Tag saved.", "success")
            return redirect(url_for("manage.tags"))
        except v.ValidationError as exc:
            error, status = str(exc), 400
        except IntegrityError as exc:
            if exc.errno != 1062:
                raise
            error, status = "You already have a tag with that name.", 409
    return render_template("tag_form.html", tag=tag, error=error), status


@bp.post("/tags/<int:tag_id>/delete")
@login_required
def delete_tag(tag_id):
    with db.atomic():
        owned_tag(tag_id, lock=True)
        touch_bubbles_with_tag(tag_id)
        db.execute("DELETE FROM Tags WHERE user_id = %s AND tag_id = %s", (user_id(), tag_id))
    flash("Tag deleted.", "success")
    return redirect(url_for("manage.tags"))


@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    error = None
    if request.method == "POST":
        try:
            color = v.color(request.form.get("color", ""))
            view = request.form.get("view", "")
            sort = request.form.get("sort", "")
            if view not in v.VIEWS or sort not in v.SORTS:
                raise v.ValidationError("Choose a valid view and sort order.")
            db.execute(
                """UPDATE User_Settings SET theme_color = %s, default_view = %s, default_sort = %s
                   WHERE user_id = %s""",
                (color, view, sort, user_id()),
            )
            flash("Preferences saved.", "success")
            return redirect(url_for("manage.settings"))
        except v.ValidationError as exc:
            error = str(exc)
    presets = db.rows(
        "SELECT theme_id, theme_name, hex_color FROM Theme_Presets WHERE is_active = 1 ORDER BY theme_id"
    )
    return render_template(
        "settings.html", presets=presets, views=v.VIEWS, sorts=v.SORTS, error=error,
    ), 400 if error else 200


@bp.get("/themes")
@login_required
def themes():
    sql = "SELECT theme_id, theme_name, hex_color, is_active FROM Theme_Presets"
    if not g.is_admin:
        sql += " WHERE is_active = 1"
    presets = db.rows(sql + " ORDER BY theme_id")
    return render_template("themes.html", presets=presets)


@bp.route("/themes/new", methods=["GET", "POST"])
@bp.route("/themes/<int:theme_id>", methods=["GET", "POST"])
@login_required
def theme_form(theme_id=None):
    theme = None
    if theme_id is not None:
        theme = db.one(
            "SELECT theme_id, theme_name, hex_color, is_active FROM Theme_Presets WHERE theme_id = %s",
            (theme_id,),
        )
        if not theme or (not theme["is_active"] and not g.is_admin):
            abort(404)
    if (theme is None or request.method == "POST") and not g.is_admin:
        abort(403)
    error = None
    status = 200
    if request.method == "POST":
        try:
            name = v.text_field(request.form.get("name", ""), "Theme name", 30)
            color = v.color(request.form.get("color", ""))
            active = request.form.get("active") == "1"
            if theme is None:
                db.execute(
                    "INSERT INTO Theme_Presets (theme_name, hex_color, is_active) VALUES (%s, %s, %s)",
                    (name, color, active),
                )
            else:
                db.execute(
                    "UPDATE Theme_Presets SET theme_name = %s, hex_color = %s, is_active = %s WHERE theme_id = %s",
                    (name, color, active, theme_id),
                )
            flash("Theme preset saved.", "success")
            return redirect(url_for("manage.themes"))
        except v.ValidationError as exc:
            error, status = str(exc), 400
        except IntegrityError as exc:
            if exc.errno != 1062:
                raise
            error, status = "A preset already uses that color.", 409
    return render_template("theme_form.html", theme=theme, error=error), status


DEMO_TABLES = {
    "users": (
        "Demo users",
        "SELECT user_id, username AS Username, nickname AS Nickname, created_at AS 'Created (UTC)' FROM Users",
    ),
    "settings": (
        "Demo settings",
        """SELECT s.user_id, u.username AS Username, s.theme_color AS Color,
                  s.default_view AS View, s.default_sort AS Sort
           FROM User_Settings AS s JOIN Users AS u ON u.user_id = s.user_id""",
    ),
}


@bp.get("/demo/<kind>")
@bp.get("/demo/<kind>/<int:record>")
@admin_required
def demo_forms(kind, record=None):
    if kind not in DEMO_TABLES:
        abort(404)
    title, query = DEMO_TABLES[kind]
    if record is not None:
        key = "s.user_id" if kind == "settings" else "user_id"
        item = db.one(query + f" WHERE {key} = %s", (record,))
        if not item:
            abort(404)
        return render_template("demo_forms.html", title=title, kind=kind, item=item)
    return render_template(
        "demo_forms.html", title=title, kind=kind, records=db.rows(query + " ORDER BY Username"),
    )
