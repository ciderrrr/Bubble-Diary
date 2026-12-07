from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from mysql.connector import DatabaseError

from . import db, validation as v
from .auth import login_required


bp = Blueprint("diary", __name__)
PAGE_SIZE = 24
SORT_SQL = {
    "created_at": "b.created_at DESC, b.bubble_id DESC",
    "updated_at": "b.updated_at DESC, b.bubble_id DESC",
    "title": "COALESCE(b.title, LEFT(b.content, 20)), b.bubble_id",
}
# Guarantee a new optimistic lock version even for writes in the same microsecond.
NEXT_VERSION = "GREATEST(UTC_TIMESTAMP(6), updated_at + INTERVAL 1 MICROSECOND)"
TRASH_COLUMNS = """deleted_at, deleted_at + INTERVAL 30 DAY AS expires_at,
                   deleted_at <= UTC_TIMESTAMP(6) - INTERVAL 30 DAY AS expired"""


@dataclass
class CreateTicket:
    owner: int
    expires_at: float
    saving: bool = False
    saved: bool = False


class CreateTickets:
    """Suppress duplicate creates from the same form in the local app process."""

    def __init__(self):
        self.tickets = {}
        self.lock = Lock()

    def issue(self, owner):
        with self.lock:
            now = monotonic()
            self.tickets = {
                token: ticket for token, ticket in self.tickets.items()
                if ticket.saving or ticket.expires_at > now
            }
            token = token_urlsafe(24)
            self.tickets[token] = CreateTicket(owner, now + 3600)
            return token

    def begin(self, token, owner):
        with self.lock:
            ticket = self.tickets.get(token)
            if not ticket or ticket.owner != owner or ticket.expires_at <= monotonic():
                return "expired"
            if ticket.saving:
                return "saving"
            if ticket.saved:
                return "saved"
            ticket.saving = True
            return "ready"

    def finish(self, token, saved):
        with self.lock:
            ticket = self.tickets[token]
            ticket.saving = False
            ticket.saved = saved


def user_id():
    return g.user["user_id"]


def owned_bubble(bubble_id, lock=False):
    query = "SELECT * FROM Bubbles WHERE user_id = %s AND bubble_id = %s AND is_deleted = 0"
    if lock:
        query += " FOR UPDATE"
    bubble = db.one(query, (user_id(), bubble_id))
    if not bubble:
        abort(404)
    return bubble


def tags_for_user():
    return db.rows(
        "SELECT tag_id, tag_name, tag_color FROM Tags WHERE user_id = %s ORDER BY tag_name",
        (user_id(),),
    )


def linked_tags(bubble_id):
    return db.rows(
        """SELECT bt.bubble_tag_id, t.tag_id, t.tag_name, t.tag_color
           FROM Bubble_Tags AS bt
           JOIN Tags AS t ON t.user_id = bt.user_id AND t.tag_id = bt.tag_id
           WHERE bt.user_id = %s AND bt.bubble_id = %s ORDER BY t.tag_name""",
        (user_id(), bubble_id),
    )


def update_version(bubble_id):
    db.execute(
        f"UPDATE Bubbles SET updated_at = {NEXT_VERSION} WHERE user_id = %s AND bubble_id = %s",
        (user_id(), bubble_id),
    )


def dashboard_filters():
    args = request.args
    filters = {
        "q": args.get("q", "").strip()[:100],
        "tag": args.get("tag", ""),
        "start": args.get("start", ""),
        "end": args.get("end", ""),
        "favorites": args.get("favorites") == "1",
        "view": args.get("view") or g.user["default_view"] or "Bubble",
        "sort": args.get("sort") or g.user["default_sort"] or "created_at",
    }
    if filters["view"] not in v.VIEWS or filters["sort"] not in SORT_SQL:
        raise v.ValidationError("Choose a valid view and sort order.")
    predicates = ["b.user_id = %s", "b.is_deleted = 0"]
    params = [user_id()]
    if filters["q"]:
        keyword = filters["q"].replace("!", "!!").replace("%", "!%").replace("_", "!_")
        predicates.append("(b.title LIKE %s ESCAPE '!' OR b.content LIKE %s ESCAPE '!')")
        params.extend((f"%{keyword}%", f"%{keyword}%"))
    if filters["tag"]:
        predicates.append(
            """EXISTS (SELECT 1 FROM Bubble_Tags AS bt
                       WHERE bt.user_id = b.user_id AND bt.bubble_id = b.bubble_id AND bt.tag_id = %s)"""
        )
        params.append(v.record_id(filters["tag"]))
    if filters["favorites"]:
        predicates.append("b.is_favorite = 1")
    try:
        start = date.fromisoformat(filters["start"]) if filters["start"] else None
        end = date.fromisoformat(filters["end"]) if filters["end"] else None
    except ValueError as exc:
        raise v.ValidationError("Enter a valid date range.") from exc
    if start and end and start > end:
        raise v.ValidationError("The start date must be on or before the end date.")
    if start:
        predicates.append("b.created_at >= %s")
        params.append(datetime.combine(start, time.min))
    if end:
        predicates.append("b.created_at <= %s")
        params.append(datetime.combine(end, time.max))
    return filters, " AND ".join(predicates), params


def list_bubbles(where, params, order, page):
    result = db.rows(
        f"""SELECT b.bubble_id, b.title, LEFT(b.content, 240) AS preview, b.color, b.size,
                   CHAR_LENGTH(b.content) AS content_length,
                   b.is_favorite, b.created_at, b.updated_at
            FROM Bubbles AS b WHERE {where}
            ORDER BY {order} LIMIT %s OFFSET %s""",
        (*params, PAGE_SIZE + 1, (page - 1) * PAGE_SIZE),
    )
    visible = result[:PAGE_SIZE]
    tags = defaultdict(list)
    if visible:
        ids = [bubble["bubble_id"] for bubble in visible]
        placeholders = ", ".join("%s" for _ in ids)
        for row in db.rows(
            f"""SELECT bt.bubble_id, t.tag_id, t.tag_name, t.tag_color
                FROM Bubble_Tags AS bt
                JOIN Tags AS t ON bt.user_id = t.user_id AND bt.tag_id = t.tag_id
                WHERE bt.user_id = %s AND bt.bubble_id IN ({placeholders})
                ORDER BY t.tag_name""",
            (user_id(), *ids),
        ):
            tags[row["bubble_id"]].append(row)
    return visible, tags, len(result) > PAGE_SIZE


def page_number():
    try:
        return v.record_id(request.args.get("page", "1"))
    except v.ValidationError:
        abort(400, "Choose a valid page number.")


@bp.get("/dashboard")
@login_required
def dashboard():
    try:
        filters, where, params = dashboard_filters()
    except v.ValidationError as exc:
        abort(400, str(exc))
    page = page_number()
    bubbles, tags, has_next = list_bubbles(where, params, SORT_SQL[filters["sort"]], page)
    return render_template(
        "dashboard.html", bubbles=bubbles, tags=tags, available_tags=tags_for_user(),
        filters=filters, sorts=v.SORTS, page=page, has_next=has_next,
    )


def submitted_bubble():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "")
    if len(title) > 100:
        raise v.ValidationError("Title must be at most 100 characters.")
    if not content.strip():
        raise v.ValidationError("Write something in your bubble first.")
    if len(content.encode("utf-8")) > 16_777_215:
        raise v.ValidationError("This bubble is too large for the database.")
    return (
        title or None, content, v.color(request.form.get("color", "")), v.bubble_size(content),
        request.form.get("favorite") == "1",
    )


def submitted_tags():
    tag_ids = {v.record_id(raw) for raw in request.form.getlist("tag_ids")}
    if not tag_ids:
        return set()
    placeholders = ", ".join("%s" for _ in tag_ids)
    owned = db.rows(
        f"SELECT tag_id FROM Tags WHERE user_id = %s AND tag_id IN ({placeholders}) FOR SHARE",
        (user_id(), *sorted(tag_ids)),
    )
    if len(owned) != len(tag_ids):
        raise v.ValidationError("One of those tags is unavailable.")
    return tag_ids


def replace_tags(bubble_id, desired, previous):
    for tag_id in previous - desired:
        db.execute(
            "DELETE FROM Bubble_Tags WHERE user_id = %s AND bubble_id = %s AND tag_id = %s",
            (user_id(), bubble_id, tag_id),
        )
    db.insert_many(
        "INSERT INTO Bubble_Tags (user_id, bubble_id, tag_id) VALUES (%s, %s, %s)",
        [(user_id(), bubble_id, tag_id) for tag_id in sorted(desired - previous)],
    )


def bubble_form(bubble=None, ticket=None, error=None, status=200):
    selected = {str(t["tag_id"]) for t in linked_tags(bubble["bubble_id"])} if bubble else set()
    if request.method == "POST":
        selected = set(request.form.getlist("tag_ids"))
    return render_template(
        "bubble_form.html", bubble=bubble, available_tags=tags_for_user(), selected=selected,
        ticket=ticket, error=error,
    ), status


@bp.route("/bubbles/new", methods=["GET", "POST"])
@login_required
def create_bubble():
    tickets = current_app.extensions["bubble_tickets"]
    owner = user_id()
    if request.method == "GET":
        return bubble_form(ticket=tickets.issue(owner))

    token = request.form.get("create_ticket", "")
    state = tickets.begin(token, owner)
    if state == "expired":
        return bubble_form(
            ticket=tickets.issue(owner), error="The form expired. Review your entry and save again.", status=409,
        )
    if state == "saved":
        return redirect(url_for("diary.dashboard"))
    if state == "saving":
        abort(409, "This bubble is already being saved.")
    saved = False
    try:
        values = submitted_bubble()
        with db.atomic():
            desired = submitted_tags()
            _, bubble_id = db.execute(
                """INSERT INTO Bubbles (user_id, title, content, color, size, is_favorite)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (owner, *values),
            )
            replace_tags(bubble_id, desired, set())
        saved = True
    except v.ValidationError as exc:
        return bubble_form(ticket=token, error=str(exc), status=400)
    finally:
        tickets.finish(token, saved)
    flash("Bubble saved.", "success")
    return redirect(url_for("diary.dashboard"))


@bp.route("/bubbles/<int:bubble_id>", methods=["GET", "POST"])
@login_required
def edit_bubble(bubble_id):
    bubble = owned_bubble(bubble_id)
    if request.method == "GET":
        return bubble_form(bubble=bubble)
    try:
        values = submitted_bubble()
        with db.atomic():
            bubble = owned_bubble(bubble_id, lock=True)
            if request.form.get("version") != bubble["updated_at"].isoformat(timespec="microseconds"):
                abort(409, "This bubble changed after you opened it. Reopen it before saving.")
            desired = submitted_tags()
            previous = {tag["tag_id"] for tag in linked_tags(bubble_id)}
            db.execute(
                f"""UPDATE Bubbles SET title = %s, content = %s, color = %s, size = %s,
                           is_favorite = %s, updated_at = {NEXT_VERSION}
                    WHERE user_id = %s AND bubble_id = %s""",
                (*values, user_id(), bubble_id),
            )
            replace_tags(bubble_id, desired, previous)
    except v.ValidationError as exc:
        return bubble_form(bubble=bubble, error=str(exc), status=400)
    flash("Changes saved.", "success")
    return redirect(url_for("diary.dashboard"))


@bp.post("/bubbles/<int:bubble_id>/delete")
@login_required
def delete_bubble(bubble_id):
    with db.atomic():
        bubble = owned_bubble(bubble_id, lock=True)
        version = request.form.get("version")
        if version is not None and version != bubble["updated_at"].isoformat(timespec="microseconds"):
            abort(409, "This bubble changed after you opened it. Reopen it before moving it to Trash.")
        db.execute(
            f"UPDATE Bubbles SET is_deleted = 1, updated_at = {NEXT_VERSION} WHERE user_id = %s AND bubble_id = %s",
            (user_id(), bubble_id),
        )
    flash("Bubble moved to Trash. You can restore it within 30 days.", "success")
    return redirect(url_for("diary.trash"))


@bp.get("/trash")
@login_required
def trash():
    page = page_number()
    bubbles = db.rows(
        f"""SELECT bubble_id, title, LEFT(content, 240) AS preview, color, {TRASH_COLUMNS}
            FROM Bubbles WHERE user_id = %s AND is_deleted = 1
            ORDER BY deleted_at DESC, bubble_id DESC LIMIT %s OFFSET %s""",
        (user_id(), PAGE_SIZE + 1, (page - 1) * PAGE_SIZE),
    )
    return render_template(
        "trash.html", bubbles=bubbles[:PAGE_SIZE], page=page, has_next=len(bubbles) > PAGE_SIZE,
    )


@bp.get("/trash/<int:bubble_id>")
@login_required
def trashed_bubble(bubble_id):
    bubble = db.one(
        f"""SELECT bubble_id, title, content, color, is_favorite, {TRASH_COLUMNS}
            FROM Bubbles WHERE user_id = %s AND bubble_id = %s AND is_deleted = 1""",
        (user_id(), bubble_id),
    )
    if not bubble:
        abort(404)
    return render_template("trashed_bubble.html", bubble=bubble, tags=linked_tags(bubble_id))


@bp.post("/trash/<int:bubble_id>/restore")
@login_required
def restore_bubble(bubble_id):
    try:
        db.execute("CALL sp_restore_bubble(%s, %s)", (user_id(), bubble_id))
    except DatabaseError as exc:
        if exc.sqlstate == "45000":
            abort(404, "This bubble is unavailable for restoration.")
        raise
    flash("Bubble restored to your diary.", "success")
    return redirect(url_for("diary.trash"))


@bp.post("/trash/<int:bubble_id>/delete")
@login_required
def permanently_delete_bubble(bubble_id):
    count, _ = db.execute(
        "DELETE FROM Bubbles WHERE user_id = %s AND bubble_id = %s AND is_deleted = 1",
        (user_id(), bubble_id),
    )
    if not count:
        abort(404)
    flash("Bubble permanently deleted.", "success")
    return redirect(url_for("diary.trash"))


@bp.post("/trash/empty")
@login_required
def empty_trash():
    db.execute("CALL sp_empty_trash(%s)", (user_id(),))
    flash("Trash emptied.", "success")
    return redirect(url_for("diary.trash"))


@bp.get("/bubbles/<int:bubble_id>/tags")
@login_required
def bubble_tags(bubble_id):
    bubble = owned_bubble(bubble_id)
    return render_template("bubble_tags.html", bubble=bubble, tags=linked_tags(bubble_id))


@bp.route("/bubbles/<int:bubble_id>/tags/new", methods=["GET", "POST"])
@bp.route("/bubbles/<int:bubble_id>/tags/<int:tag_id>", methods=["GET", "POST"])
@login_required
def association_form(bubble_id, tag_id=None):
    bubble = owned_bubble(bubble_id)
    links = linked_tags(bubble_id)
    link = next((link for link in links if link["tag_id"] == tag_id), None)
    if tag_id is not None and link is None:
        abort(404)
    error = None
    if request.method == "POST":
        try:
            with db.atomic():
                owned_bubble(bubble_id, lock=True)
                previous = {row["tag_id"] for row in linked_tags(bubble_id)}
                if tag_id is None:
                    chosen = v.record_id(request.form.get("tag_id", ""))
                    tag = db.one(
                        "SELECT tag_id FROM Tags WHERE user_id = %s AND tag_id = %s FOR SHARE",
                        (user_id(), chosen),
                    )
                    if not tag or chosen in previous:
                        raise v.ValidationError("Choose an available tag.")
                    desired = previous | {chosen}
                else:
                    desired = previous - {tag_id}
                replace_tags(bubble_id, desired, previous)
                if desired != previous:
                    update_version(bubble_id)
            flash("Bubble tags updated.", "success")
            return redirect(url_for("diary.bubble_tags", bubble_id=bubble_id))
        except v.ValidationError as exc:
            error = str(exc)
    linked = {entry["tag_id"] for entry in links}
    available = [tag for tag in tags_for_user() if tag["tag_id"] not in linked]
    return render_template(
        "association_form.html", bubble=bubble, link=link, available=available, error=error,
    ), 400 if error else 200
