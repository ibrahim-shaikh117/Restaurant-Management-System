from app.db import get_conn

#-------Category
def list_category():
    with get_conn() as conn:
        return conn.execute(
            "SELECT id, name, sort_order, is_active FROM menu_categories ORDER BY sort_order, name"
        ).fetchall()

def create_category(name, sort_order):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO menu_categories(name, sort_order) VALUES(%s, %s)",(name, sort_order),
        )


def set_category_active(category_id, active):
    with get_conn() as conn:
        curr = conn.execute(
            "UPDATE menu_categories SET is_active = %s where id = %s",(active, category_id),
        )
    return curr.rowcount


#-------Menu Items 
def list_items(search=None, category_id=None):
    params = []
    sql = (
        "SELECT mi.id, mi.name, mi.price, mi.is_available, mi.is_active, "
        "mi.category_id, mc.name AS category_name "
        "FROM menu_items mi "
        "JOIN menu_categories mc ON mc.id = mi.category_id "
        "WHERE true "
    )
    if search:
        sql +=  "AND mi.name ILIKE %s "
        params.append(f"%{search}%")

    if category_id:
        sql += "AND mi.category_id = %s "
        params.append(category_id)

    sql += ("ORDER BY mc.sort_order, mc.name, mi.name ")
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()



def get_item(item_id):
    with get_conn() as conn:
        return conn.execute(
            "SELECT id, category_id, name, price, is_available, is_active "
            "FROM menu_items WHERE id = %s", (item_id,),
        ).fetchone()


def create_item(category_id, name, price):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO menu_items(category_id, name, price) "
            "VALUES(%s, %s, %s)", (category_id, name, price),
        )

def set_item_active(item_id, active):
    with get_conn() as conn:
        curr = conn.execute(
            "UPDATE menu_items SET is_active = %s WHERE id = %s",(active, item_id),
        )
        return curr.rowcount

def update_item(item_id, category_id, name, price):
    with get_conn() as conn:
        curr = conn.execute(
            "UPDATE menu_items SET category_id = %s, name=%s, price=%s where id=%s", 
            (category_id, name, price, item_id)
        )
        return curr.rowcount

#-------Waiter View
def list_active_items():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT mc.name as category_name, mi.id, mi.name, mi.price, mi.is_available "
            "FROM menu_categories mc "
            "JOIN menu_items mi on mi.category_id = mc.id "
            "WHERE mc.is_active AND mi.is_active "
            "ORDER BY mc.sort_order, mc.name, mi.name "
        ).fetchall()

    grouped = {}
    for row in rows:
        grouped.setdefault(row["category_name"], []).append(row)

    return grouped