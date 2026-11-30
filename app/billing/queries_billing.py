from decimal import ROUND_HALF_UP, Decimal

from app.db import get_conn


class BillError(Exception):
    pass


DEFAULT_SETTINGS = {
    "restaurant_name": "My Restaurant",
    "address": None,
    "phone": None,
    "default_tax_percent": Decimal("5.00"),
}


# ---------------- Settings ----------------


def get_settings():
    with get_conn() as conn:
        row = conn.execute(
            "SELECT restaurant_name, address, phone, default_tax_percent "
            "FROM restaurant_settings WHERE id = 1"
        ).fetchone()
    return row or DEFAULT_SETTINGS


def save_settings(name, address, phone, tax_percent):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO restaurant_settings "
            "    (id, restaurant_name, address, phone, default_tax_percent) "
            "VALUES (1, %s, %s, %s, %s) "
            "ON CONFLICT (id) DO UPDATE SET "
            "    restaurant_name = EXCLUDED.restaurant_name, "
            "    address = EXCLUDED.address, "
            "    phone = EXCLUDED.phone, "
            "    default_tax_percent = EXCLUDED.default_tax_percent",
            (name, address or None, phone or None, tax_percent),
        )


# ---------------- Creating and paying bills ----------------


def count_unserved(order_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM order_items "
            "WHERE order_id = %s AND status NOT IN ('served', 'cancelled')",
            (order_id,),
        ).fetchone()
    return row["n"]


def get_bill_id_for_order(order_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM bills WHERE order_id = %s", (order_id,)
        ).fetchone()
    return row["id"] if row else None


def create_bill(order_id, discount, tax_percent, user_id):
    with get_conn() as conn:
        with conn.transaction():
            order = conn.execute(
                "UPDATE orders SET status = 'billed', closed_at = now() "
                "WHERE id = %s AND status = 'open' "
                "  AND EXISTS (SELECT 1 FROM order_items "
                "              WHERE order_id = %s AND status <> 'cancelled') "
                "  AND NOT EXISTS (SELECT 1 FROM order_items "
                "                  WHERE order_id = %s "
                "                    AND status NOT IN ('served', 'cancelled')) "
                "RETURNING table_id",
                (order_id, order_id, order_id),
            ).fetchone()

            if order is None:
                raise BillError(
                    "This order can't be billed yet. It needs at least one item, "
                    "and every item must be served (or cancelled)."
                )

            subtotal = conn.execute(
                "SELECT COALESCE(SUM(unit_price * qty), 0) AS subtotal "
                "FROM order_items WHERE order_id = %s AND status <> 'cancelled'",
                (order_id,),
            ).fetchone()["subtotal"]

            if discount > subtotal:
                raise BillError("Discount can't be greater than the subtotal.")

            tax_amount = ((subtotal - discount) * tax_percent / Decimal(100)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            total = subtotal - discount + tax_amount

            bill = conn.execute(
                "INSERT INTO bills "
                "    (order_id, subtotal, discount, tax_percent, tax_amount, total, created_by) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (order_id, subtotal, discount, tax_percent, tax_amount, total, user_id),
            ).fetchone()

            conn.execute(
                "UPDATE restaurant_tables SET status = 'billing' WHERE id = %s",
                (order["table_id"],),
            )
            return bill["id"]


def mark_paid(bill_id, payment_method):
    with get_conn() as conn:
        with conn.transaction():
            row = conn.execute(
                "UPDATE bills SET payment_method = %s, paid_at = now() "
                "WHERE id = %s AND paid_at IS NULL RETURNING order_id",
                (payment_method, bill_id),
            ).fetchone()

            if row is None:
                return False

            conn.execute(
                "UPDATE restaurant_tables SET status = 'free' "
                "WHERE id = (SELECT table_id FROM orders WHERE id = %s)",
                (row["order_id"],),
            )
            return True


# ---------------- Reading ----------------


def get_bill(bill_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT b.id, b.order_id, b.subtotal, b.discount, b.tax_percent, "
            "       b.tax_amount, b.total, b.payment_method, b.created_at, b.paid_at, "
            "       t.table_number, w.full_name AS waiter_name, a.full_name AS cashier_name "
            "FROM bills b "
            "JOIN orders o ON o.id = b.order_id "
            "JOIN restaurant_tables t ON t.id = o.table_id "
            "LEFT JOIN users w ON w.id = o.waiter_id "
            "JOIN users a ON a.id = b.created_by "
            "WHERE b.id = %s",
            (bill_id,),
        ).fetchone()


def get_bill_lines(order_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT mi.name, oi.qty, oi.unit_price, oi.qty * oi.unit_price AS line_total "
            "FROM order_items oi "
            "JOIN menu_items mi ON mi.id = oi.menu_item_id "
            "WHERE oi.order_id = %s AND oi.status <> 'cancelled' "
            "ORDER BY oi.created_at, oi.id",
            (order_id,),
        ).fetchall()


def list_bills(start, end_exclusive):
    with get_conn() as conn:
        return conn.execute(
            "SELECT b.id, b.total, b.created_at, b.paid_at, b.payment_method, "
            "       t.table_number "
            "FROM bills b "
            "JOIN orders o ON o.id = b.order_id "
            "JOIN restaurant_tables t ON t.id = o.table_id "
            "WHERE b.created_at >= %s AND b.created_at < %s "
            "ORDER BY b.created_at DESC",
            (start, end_exclusive),
        ).fetchall()


def bills_summary(start, end_exclusive):
    with get_conn() as conn:
        return conn.execute(
            "SELECT COUNT(*) AS bill_count, "
            "       COALESCE(SUM(total) FILTER (WHERE paid_at IS NOT NULL), 0) AS paid_total, "
            "       COALESCE(SUM(total) FILTER (WHERE paid_at IS NULL), 0) AS unpaid_total "
            "FROM bills WHERE created_at >= %s AND created_at < %s",
            (start, end_exclusive),
        ).fetchone()
