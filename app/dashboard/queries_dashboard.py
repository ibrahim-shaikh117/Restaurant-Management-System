from app.db import get_conn


# -------------------Live--------
def live_counts():
    with get_conn() as conn:
        return conn.execute(
            "SELECT COUNT(DISTINCT o.id) AS open_orders, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'pending') AS pending, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'cooking') AS cooking, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'ready') AS ready "
            "FROM orders o "
            "LEFT JOIN order_items oi ON oi.order_id = o.id "
            "WHERE o.status = 'open'"
        ).fetchone()

def table_counts():
    with get_conn() as conn:
        return conn.execute(
            "SELECT COUNT(*) FILTER (WHERE status = 'free') AS free, "
            " COUNT(*) FILTER (WHERE status = 'occupied') AS occupied, "
            " COUNT(*) FILTER (WHERE status = 'billing') AS billing, "
            " COUNT(*) AS total "
            "FROM restaurant_tables WHERE is_active"
        ).fetchone()


def list_live_orders():
    with get_conn() as conn:
        return conn.execute(
            "SELECT o.id, o.created_at, t.table_number, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'pending') AS pending, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'cooking') AS cooking, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'ready') AS ready, "
            "COUNT(oi.id) FILTER (WHERE oi.status = 'served') AS served "
            "FROM orders o "
            "JOIN restaurant_tables t ON t.id = o.table_id "
            "LEFT JOIN order_items oi ON oi.order_id = o.id "
            "WHERE o.status = 'open' "
            "GROUP BY o.id, t.table_number "
            "ORDER BY o.created_at"
        ).fetchall() 


# --------------Reports(Date range)-------
def daily_billed(start, end):
    with get_conn() as conn:
        return conn.execute(
            "SELECT d.day::date AS day, "
            "COUNT(b.id) as bills, "
            "COALESCE(SUM(b.total), 0) AS revenue "
            "FROM generate_series(%s::date, %s::date, interval '1 day') AS d(day) "
            "LEFT JOIN bills b ON b.created_at::date = d.day::date "
            "GROUP BY d.day "
            "ORDER BY d.day ",
            (start, end),
        ).fetchall()


def top_items(start, end_exclusive):
    with get_conn() as conn:
        return conn.execute(
            "SELECT item_name, SUM(qty) AS qty_sold, SUM(line_total) AS revenue "
            "FROM billed_lines "
            "WHERE billed_at >= %s AND billed_at < %s "
            "GROUP BY menu_item_id, item_name "
            "ORDER BY revenue DESC, item_name "
            "LIMIT 5",(start, end_exclusive),
        ).fetchall()


def revenue_by_category(start, end_exclusive):
    with get_conn() as conn:
        return conn.execute(
            "SELECT category_name, SUM(qty) AS qty_sold, SUM(line_total) AS revenue "
            "FROM billed_lines "
            "WHERE billed_at >= %s AND billed_at < %s "
            "GROUP BY category_id, category_name "
            "ORDER BY revenue DESC, category_name ",
            (start, end_exclusive),
        ).fetchall()

def busiest_hour(start, end_exclusive):
    with get_conn() as conn:
        return conn.execute(
            "SELECT EXTRACT(HOUR FROM created_at)::int AS hour, "
            "COUNT(*) as bills, "
            "COALESCE(SUM(total), 0) as revenue "
            "FROM bills "
            "WHERE created_at >= %s AND created_at < %s "
            "GROUP BY 1 "
            "ORDER BY bills DESC, revenue DESC, hour "
            "LIMIT 1",
            (start, end_exclusive),
        ).fetchone()
