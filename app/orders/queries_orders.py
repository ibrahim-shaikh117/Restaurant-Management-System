from app.db import get_conn


# ---------Tables--------
def list_tables(only_active=False):
    sql = (
        "SELECT t.id, t.table_number, t.seats, t.status, t.is_active, "
        "       o.id AS open_order_id, "
        "       COUNT(oi.id) FILTER (WHERE oi.status = 'ready') AS ready_count "
        "FROM restaurant_tables t "
        "LEFT JOIN orders o ON o.table_id = t.id AND o.status = 'open' "
        "LEFT JOIN order_items oi ON oi.order_id = o.id "
    )
    if only_active:
        sql += "WHERE t.is_active "
    sql += "GROUP BY t.id, o.id " "ORDER BY length(t.table_number), t.table_number"

    with get_conn() as conn:
        return conn.execute(sql).fetchall()


def serve_order_item(order_id, order_item_id, user_id):
    """Only ready items can be served. Returns rows changed."""
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE order_items "
            "SET status = 'served', status_changed_by = %s, status_changed_at = now() "
            "WHERE id = %s AND order_id = %s AND status = 'ready'",
            (user_id, order_item_id, order_id),
        )
        return cur.rowcount


def create_table(table_number, seats):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO restaurant_tables(table_number, seats) VALUES(%s, %s)",(table_number, seats),
        )

def set_table_active(table_id, active):
    with get_conn() as conn:
        curr = conn.execute(
            "UPDATE restaurant_tables SET is_active = %s WHERE id = %s AND status = 'free'",
            (active, table_id),
        )
    return curr.rowcount

# --------------Orders--------
def open_order(table_id, waiter_id):
    with get_conn() as conn:
        with conn.transaction():
            row =  conn.execute(
                "UPDATE restaurant_tables SET status = 'occupied' WHERE id = %s AND status = 'free' AND is_active RETURNING id ",
                (table_id,),
            ).fetchone()
            if row is None:
                return None

            order = conn.execute(
                "INSERT INTO orders(table_id, waiter_id) VALUES(%s, %s) RETURNING id",
                (table_id, waiter_id),
            ).fetchone()
            return order["id"]


def get_order(order_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT o.id, o.status, o.created_at, o.table_id, t.table_number, " 
            "u.full_name as waiter_name " 
            "FROM orders o " 
            "JOIN restaurant_tables t ON t.id = o.table_id " 
            "LEFT JOIN users u on u.id = o.waiter_id WHERE o.id = %s", (order_id,),
        ).fetchone()

def get_order_item(order_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT oi.id, oi.qty, oi.unit_price, oi.status, "
            "oi.unit_price * oi.qty as line_total, mi.name "
            "FROM order_items oi "
            "JOIN menu_items mi on mi.id = oi.menu_item_id "
            "WHERE oi.order_id = %s ORDER BY oi.created_at, oi.id",(order_id,),
        ).fetchall()

def get_subtotal(order_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(qty*unit_price),0) AS subtotal FROM order_items WHERE order_id = %s AND status <> 'cancelled'",
            (order_id,),
        ).fetchone()

    return row["subtotal"]


def add_order_item(order_id, menu_item_id, qty):
    with get_conn() as conn:
            cur = conn.execute(
            "INSERT INTO order_items (order_id, menu_item_id, qty, unit_price) "
            "SELECT o.id, mi.id, %s, mi.price "
            "FROM menu_items mi "
            "JOIN menu_categories mc ON mc.id = mi.category_id "
            "JOIN orders o ON o.id = %s AND o.status = 'open' "
            "WHERE mi.id = %s AND mi.is_active AND mi.is_available AND mc.is_active",
            (qty, order_id, menu_item_id),
        )
    return cur.rowcount

def cancel_order_item(order_id, order_item_id, user_id):
    with get_conn() as conn:
        curr = conn.execute(
            "UPDATE order_items SET status = 'cancelled', status_changed_by = %s, status_changed_at = now() "
            "WHERE id = %s AND order_id = %s AND status = 'pending'",(user_id, order_item_id, order_id),
        )

        return curr.rowcount


def cancel_empty_order(order_id):

    with get_conn() as conn:
        with conn.transaction():
            row = conn.execute(
                "UPDATE orders SET status = 'cancelled', closed_at = now() "
                "WHERE id = %s AND status = 'open' "
                "  AND NOT EXISTS (SELECT 1 FROM order_items "
                "                  WHERE order_id = %s AND status <> 'cancelled') "
                "RETURNING table_id",
                (order_id, order_id),
            ).fetchone()
            if row is None:
                return False

            conn.execute(
                "UPDATE restaurant_tables SET status = 'free' WHERE id = %s",
                (row["table_id"],),
            )
            return True


def list_open_orders():
    with get_conn() as conn:
        return conn.execute(
            "SELECT o.id, o.created_at, t.table_number, u.full_name AS waiter_name, "
            "       COUNT(oi.id) FILTER (WHERE oi.status <> 'cancelled') AS item_count, "
            "       COALESCE(SUM(oi.qty * oi.unit_price) "
            "                FILTER (WHERE oi.status <> 'cancelled'), 0) AS subtotal "
            "FROM orders o "
            "JOIN restaurant_tables t ON t.id = o.table_id "
            "LEFT JOIN users u ON u.id = o.waiter_id "
            "LEFT JOIN order_items oi ON oi.order_id = o.id "
            "WHERE o.status = 'open' "
            "GROUP BY o.id, t.table_number, u.full_name "
            "ORDER BY o.created_at"
        ).fetchall()
