from app.db import get_conn

BALANCE_SELECT = (
    "SELECT s.id, s.name, s.phone, s.supplies, s.is_active, "
    "COALESCE(SUM(l.amount) FILTER (WHERE l.entry_type = 'purchase'), 0) AS purchased, "
    "COALESCE(SUM(l.amount) FILTER (WHERE l.entry_type = 'payment'), 0) AS paid, "
    "COALESCE(SUM(l.amount) FILTER (WHERE l.entry_type = 'purchase'), 0) "
    "  - COALESCE(SUM(l.amount) FILTER (WHERE l.entry_type = 'payment'), 0) AS balance "
    "FROM suppliers s "
    "LEFT JOIN ledger_entries l ON l.supplier_id = s.id "
)


def list_suppliers():
    with get_conn() as conn:
        return conn.execute(
            BALANCE_SELECT + "GROUP BY s.id " + "ORDER BY s.is_active DESC, s.name"
        ).fetchall()


def get_supplier(supplier_id):
    with get_conn() as conn:
        return conn.execute(
            BALANCE_SELECT + "WHERE s.id = %s GROUP BY s.id",
            (supplier_id,),
        ).fetchone()


def create_supplier(name, phone, supplies):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO suppliers (name, phone, supplies) VALUES (%s, %s, %s)",
            (name, phone or None, supplies or None),
        )


def set_supplier_active(supplier_id, active):
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE suppliers SET is_active = %s WHERE id = %s",
            (active, supplier_id),
        )
        return cur.rowcount


def add_entry(supplier_id, entry_type, amount, note, entry_date, user_id):
    """Only works for an active supplier. Returns rows inserted (0 or 1)."""
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO ledger_entries "
            "    (supplier_id, entry_type, amount, note, entry_date, created_by) "
            "SELECT s.id, %s, %s, %s, %s, %s "
            "FROM suppliers s WHERE s.id = %s AND s.is_active",
            (entry_type, amount, note or None, entry_date, user_id, supplier_id),
        )
        return cur.rowcount


def list_entries(supplier_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT l.id, l.entry_type, l.amount, l.note, l.entry_date, "
            "       u.full_name AS by_name "
            "FROM ledger_entries l "
            "JOIN users u ON u.id = l.created_by "
            "WHERE l.supplier_id = %s "
            "ORDER BY l.entry_date DESC, l.id DESC",
            (supplier_id,),
        ).fetchall()
