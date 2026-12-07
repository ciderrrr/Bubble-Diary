from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone

from flask import Blueprint, abort, render_template, request

from . import db
from .auth import login_required
from .diary import page_number, user_id


bp = Blueprint("reports", __name__)
PERIODS = {"day": "Day", "week": "Week", "month": "Month", "custom": "Custom range"}
DAYS_PER_PAGE = 14
OLDEST_DATE = date(1000, 1, 1)


def report_date(raw):
    try:
        result = date.fromisoformat(raw)
    except ValueError:
        abort(400, "Enter a valid report date.")
    if result < OLDEST_DATE:
        abort(400, "Choose a report date in the year 1000 or later.")
    return result


def report_range():
    today = datetime.now(timezone.utc).date().isoformat()
    period = request.args.get("period", "month")
    if period not in PERIODS:
        abort(400, "Choose a valid report period.")
    anchor = report_date(request.args.get("date") or today)
    if period == "custom":
        start = report_date(request.args.get("start") or today)
        end = report_date(request.args.get("end") or today)
    elif period == "month":
        start = anchor.replace(day=1)
        end = anchor.replace(day=monthrange(anchor.year, anchor.month)[1])
    elif period == "week":
        start = max(OLDEST_DATE, anchor - timedelta(days=anchor.weekday()))
        end = anchor + timedelta(days=min(6 - anchor.weekday(), (date.max - anchor).days))
    else:
        start = end = anchor
    if start > end:
        abort(400, "The start date must be on or before the end date.")
    return {"period": period, "date": anchor, "start": start, "end": end}


def date_bounds(start, end):
    return datetime.combine(start, time.min), datetime.combine(end, time.max)


@bp.get("/reports")
@login_required
def activity():
    filters = report_range()
    start, end = filters["start"], filters["end"]
    page = page_number()
    offset = (page - 1) * DAYS_PER_PAGE
    day_count = (end - start).days + 1
    if offset >= day_count:
        abort(404, "That report page is outside the selected date range.")
    page_end = end - timedelta(days=offset)
    page_days = min(DAYS_PER_PAGE, day_count - offset)
    days = {page_end - timedelta(days=index): [] for index in range(page_days)}
    page_start = min(days)

    with db.atomic():
        totals = db.one(
            """SELECT COUNT(*) AS bubble_count, COUNT(DISTINCT DATE(created_at)) AS record_days,
                      COALESCE(SUM(is_favorite), 0) AS favorite_count
               FROM Bubbles
               WHERE user_id = %s AND is_deleted = 0 AND created_at BETWEEN %s AND %s""",
            (user_id(), *date_bounds(start, end)),
        )
        bubbles = db.rows(
            """SELECT bubble_id, title, LEFT(content, 120) AS preview, color, is_favorite, created_at
               FROM Bubbles
               WHERE user_id = %s AND is_deleted = 0 AND created_at BETWEEN %s AND %s
               ORDER BY created_at DESC, bubble_id DESC""",
            (user_id(), *date_bounds(page_start, page_end)),
        )
    for bubble in bubbles:
        days[bubble["created_at"].date()].append(bubble)
    return render_template(
        "reports.html", mode="activity", periods=PERIODS, filters=filters, totals=totals, days=days,
        page=page, has_next=offset + page_days < day_count,
    )


@bp.get("/reports/tags")
@login_required
def tag_usage():
    filters = report_range()
    tags = db.rows(
        """SELECT t.tag_id, t.tag_name, t.tag_color, COUNT(b.bubble_id) AS bubble_count
           FROM Tags AS t
           LEFT JOIN Bubble_Tags AS bt ON bt.user_id = t.user_id AND bt.tag_id = t.tag_id
           LEFT JOIN Bubbles AS b ON b.user_id = bt.user_id AND b.bubble_id = bt.bubble_id
               AND b.is_deleted = 0 AND b.created_at BETWEEN %s AND %s
           WHERE t.user_id = %s
           GROUP BY t.tag_id, t.tag_name, t.tag_color
           ORDER BY bubble_count DESC, t.tag_name, t.tag_id""",
        (*date_bounds(filters["start"], filters["end"]), user_id()),
    )
    largest = max((tag["bubble_count"] for tag in tags), default=0) or 1
    return render_template(
        "reports.html", mode="tags", periods=PERIODS, filters=filters, tags=tags, largest=largest,
    )
