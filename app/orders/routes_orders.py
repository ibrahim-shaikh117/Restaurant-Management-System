from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from app.orders.queries_orders import(
    list_tables, create_table, set_table_active,
    open_order, get_order, get_order_item, get_subtotal,
    add_order_item, cancel_order_item, cancel_empty_order,
    list_open_orders, serve_order_item
)
from app.auth.decorators import role_required
from app.menu.queries import list_active_items
from app.menu.routes import parse_int

from psycopg.errors import UniqueViolation
from flask_login import current_user

orders_bp = Blueprint("orders", __name__, url_prefix="/orders")


# ----------------Admin Tables ----------------


@orders_bp.route("/tables", methods=["GET", "POST"])
@role_required("admin")
def tables():
    if request.method == "POST":
        table_number = request.form.get("table_number", "")
        seats = parse_int(request.form.get("seats" or ""))

        if not table_number:
            flash("Table Number is Required", "error")
        elif not seats or seats < 1 :
            flash("Seats must be a whole number of 1.", "error")

        else:
            try:
                create_table(table_number, seats)
            except UniqueViolation:
                flash("Table Number already exists.", "error")
            else:
                flash(f"Table {table_number} added Successfully.", "success")

        return redirect(url_for("orders.tables")) 

    return render_template("orders/tables.html", tables=list_tables())

@orders_bp.route("/tables/<int:table_id>/status", methods=["POST"])
@role_required("admin")
def set_table_active(table_id):
    make_active = request.form.get("is_active") == "1"

    if set_table_active(table_id, make_active):
        flash("Table shown" if make_active else "Table Hidded", "success")
    else:
        flash("Only a open table can be hidden or shown.", "error")

    return redirect(url_for("orders.tables"))


# ---------------Admin : Open Order ----------

@orders_bp.route("/")
@role_required("admin")
def open_list():
    return render_template("orders/open_orders.html", orders=list_open_orders())


# --------------Waiter Floor------
@orders_bp.route("/floor")
@role_required("waiter")
def floor():
    return render_template("orders/floor.html", tables=list_tables(only_active=True))


@orders_bp.route("/open/<int:table_id>", methods=["POST"])
@role_required("waiter")
def open_table(table_id, methods=["POST"]):
    try:
        order_id = open_order(table_id, current_user.id)
    except UniqueViolation:
        order_id = None

    if order_id is None:
        flash("Selected Table is Not free.", "error")
        return redirect(url_for("orders.floor"))
    return redirect(url_for("orders.order_page", order_id=order_id))


# -------------Order Page-------------

@orders_bp.route("/<int:order_id>")
@role_required("admin", "waiter")
def order_page(order_id):
    order = get_order(order_id)
    if order is None:
        abort(404)

    can_edit = order["status"] == "open" and current_user.role == "waiter"

    return render_template("orders/order.html",
                           can_edit=can_edit,
                           menu=list_active_items() if can_edit else {},
                           order=order,
                           subtotal = get_subtotal(order_id),
                           items = get_order_item(order_id)
                           )

@orders_bp.route("/<int:order_id>/items", methods=["POST"])
@role_required("waiter")
def add_item(order_id):
    item_id = parse_int(request.form.get("item_id"))
    qty = parse_int(request.form.get("qty") or "1")

    if not item_id or not qty or not 1 <= qty <= 50:
        flash("Choose and item or quantity between 1 to 50.", "error")
    elif add_order_item(order_id, item_id, qty):
        flash("Item added Successfully.", "success")
    else:
        flash("Couldn't add item (it may be Hidden/not available)", "error") 

    return redirect(url_for("orders.order_page", order_id=order_id))


@orders_bp.route("/<int:order_id>/items/<int:order_item_id>/cancel", methods=["POST"])
@role_required("admin", "waiter")
def cancel_item(order_id, order_item_id):

    if cancel_order_item(order_id, order_item_id, current_user.id):
        flash("Item Cancelled Successfully.", "success")
    else:
        flash("Only pending item can be cancelled.", "error")

    return redirect(url_for("orders.order_page", order_id=order_id))


@orders_bp.route("/<int:order_id>/cancel", methods=["POST"])
@role_required("admin", "waiter")
def cancel_order(order_id):

    if cancel_empty_order(order_id):
        flash("Order Cancelled. This table is Free again.", "success")
        return redirect(url_for("orders.floor", order_id=order_id))

    flash("Only orders with no active items can be cancelled.", "error")
    return redirect(url_for("orders.order_page", order_id=order_id))


@orders_bp.route("/<int:order_id>/items/<int:order_item_id>/serve", methods=["POST"])
@role_required("waiter")
def serve_item(order_id, order_item_id):
    if serve_order_item(order_id, order_item_id, current_user.id):
        flash("Item marked as served.", "success")
    else:
        flash("Only ready items can be served.", "error")

    return redirect(url_for("orders.order_page", order_id=order_id))
