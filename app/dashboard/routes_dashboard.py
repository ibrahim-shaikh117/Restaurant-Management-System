from datetime import timedelta, date

from flask import Blueprint, request, render_template

from app.auth.decorators import role_required

from app.billing.queries_billing import bills_summary

from app.dashboard.queries_dashboard import (
    live_counts, table_counts, list_live_orders,
    daily_billed, revenue_by_category, top_items,
    busiest_hour
)


dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/dashboard")

def parse_date(raw, default):
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return default

def with_pct(rows, key):
    top = max((r[key] for r in rows), default=0 )
    return [{**r, "pct": int(r[key] * 100 / top) if top else 0} for r in rows]


@dashboard_bp.route("/")
@role_required("admin")
def home():
    today = date.today()
    start = parse_date(request.args.get("start"), today - timedelta(days=6))
    end = parse_date(request.args.get("end"), today)

    if end < start:
        start, end = end, start

    if (end - start).days > 92:
        start = end - timedelta(days=92)

    end_exclusive = end + timedelta(days=1)

    presets = [
        ("Today", today, today),
        ("7 days", today - timedelta(days=6), today),
        ("30 days", today - timedelta(days=29), today),
    ]

    daily = daily_billed(start, end)
    categories = revenue_by_category(start, end_exclusive)

    chart_daily = {
        "labels" : [d["day"].strftime("%a %d %b") for d in daily],
        "revenue" : [float(d["revenue"]) for d in daily],
        "bills" : [d["bills"] for d in daily],
    }

    chart_categories ={
        "labels" : [c["category_name"] for c in categories],
        "revenue" : [float(c["revenue"]) for c in categories] ,
    }

    return render_template(
        "dashboard/home.html",
        start=start,
        end=end,
        presets=presets,
        live=live_counts(),
        tables=table_counts(),
        live_orders=list_live_orders(),
        summary=bills_summary(start, end_exclusive),
        top=with_pct(top_items(start, end_exclusive), "revenue"),
        categories=categories,
        chart_daily=chart_daily,
        chart_categories=chart_categories,
        busiest=busiest_hour(start, end_exclusive)
    )