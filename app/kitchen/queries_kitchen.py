from app.db import get_conn


def list_queue():
    with get_conn() as conn:
        return conn.execute(
            "SELECT oi.id, oi.qty, oi.status, oi.menu_item_id, "
            "mi.name as item_name, t.table_number, "
            "FLOOR(EXTRACT(EPOCH FROM (now() - oi.created_at))/60)::int AS wait_min "
            "FROM  order_items oi "
            "JOIN orders o ON o.id = oi.order_id "
            "JOIN restaurant_tables t on t.id = o.table_id "
            "JOIN menu_items mi ON mi.id = oi.menu_item_id "
            "WHERE oi.status in ('pending', 'cooking') AND o.status = 'open' "
            "ORDER BY oi.created_at, oi.id "
        ).fetchall()

def advance_items(order_item_id, from_status, to_status, user_id):
    with get_conn() as conn:
        curr = conn.execute(
            "UPDATE order_items SET status=%s, status_changed_by=%s, status_changed_at = now() WHERE id = %s AND status = %s",
            (to_status, user_id, order_item_id, from_status),
        )
        return curr.rowcount


def mark_unavailable(menu_item_id, user_id):
    with get_conn() as conn:
        with conn.transaction():
            rows = conn.execute(
                "UPDATE menu_items SET is_available=false WHERE id=%s RETURNING name",
                (menu_item_id,), 
            ).fetchone()


            if rows is None :
                return None

            curr = conn.execute(
    "UPDATE order_items SET status='cancelled', status_changed_by=%s, status_changed_at=now() "
    "WHERE menu_item_id=%s AND status='pending'",
    (user_id, menu_item_id),
)
            return {"name" : rows["name"], "cancelled": curr.rowcount }


def list_unavailable():
    with get_conn() as conn:
        return conn.execute(
            "SELECT mi.id, mi.name, mc.name as category_name "
            "FROM menu_items mi "
            "JOIN menu_categories mc on mc.id = mi.category_id "
            "WHERE NOT mi.is_available AND mi.is_active "
            "ORDER BY mc.sort_order, mi.name "
        ).fetchall()


def mark_available(menu_item_id):
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE menu_items SET is_available=true where id=%s ", (menu_item_id,),
        )
        return cur.rowcount
