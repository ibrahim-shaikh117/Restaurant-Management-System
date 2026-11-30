from flask import Blueprint, render_template, redirect, url_for, flash, abort, request
from app.menu.queries import (
    create_category,
    create_item, 
    list_active_items,
    list_category,
    list_items,
    set_category_active,
    update_item,
    get_item,
    set_item_active
)
from decimal import Decimal, InvalidOperation
from app.auth.decorators import role_required
from psycopg.errors import ForeignKeyViolation, UniqueViolation

menu_bp = Blueprint("menu", __name__, url_prefix="/menu")


def parse_price(raw):
    try:
        price = Decimal((raw or "").strip())
    except InvalidOperation:
        return None
    if not price.is_finite() or price < 0 or price > Decimal("99999999.99"):
        return None
    return price.quantize(Decimal("0.01"))


def parse_int(raw):
    try:
        return int((raw or "").strip())
    except ValueError:
        return None

# -------- Admin/ waiter read-only menu

@menu_bp.route("/")
@role_required("admin", "waiter")
def view():
    return render_template("menu/view.html", menu=list_active_items())

# --------admin: manage

@menu_bp.route("/manage")
@role_required("admin")
def manage():
    q = request.args.get("q", "").strip()
    category_id = parse_int(request.args.get("category_id", "").strip())

    return render_template(
        "menu/manage.html",
        categories = list_category(),
        q=q,
        items = list_items(search=q or None, category_id=category_id),
        selected_category = category_id
    )

@menu_bp.route("/category", methods=["POST"])
@role_required("admin")
def add_category():
    name = request.form.get("name", "").strip()
    sort_order = parse_int(request.form.get("sort_order") or "0")

    if not name:
        flash("Category Name is required.", "error")
    elif sort_order is None:
        flash("Sort Order must be a whole number.", "error")

    else:
        try:
            create_category(name, sort_order)
        except UniqueViolation:
            flash("Category name is already exists.", "error")
        else:
            flash(f"{name} added successfully.", "success")

    return redirect(url_for("menu.manage"))

@menu_bp.route("/categories/<int:category_id>/status", methods=["POST"])
@role_required("admin")
def category_status(category_id):
    make_active = request.form.get("is_active") == "1"
    if set_category_active(category_id, make_active):
        flash("Category Shown." if make_active else "Category Hidden.", "success")
    else:
        flash("Category Not found.", "error")

    return redirect(url_for("menu.manage"))


@menu_bp.route("/items", methods=["POST"])
@role_required("admin")
def add_item():
    name = request.form.get("name")
    price = parse_price(request.form.get("price"))
    category_id = parse_int(request.form.get("category_id"))

    if not name:
        flash("Name is Required.", "error")
    elif price is None:
        flash("Enter a valid price 0 or more.", "error")
    elif price < 0:
            flash("Enter a valid price 0 or more. Can not add negative Price", "error")
    elif category_id is None:
        flash("Please choose a category.", "error")

    else:
        try:
            create_item(category_id, name, price)
        except UniqueViolation:
            flash("Item already Exists.", "error")
        except ForeignKeyViolation:
            flash("Category Does not exists.", "error")
        else:
            flash(f"Item {name} added successfully.", "success")
    
    return redirect(url_for("menu.manage"))

@menu_bp.route("/item/<int:item_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_item(item_id):
    item = get_item(item_id)
    if item is None:
        abort(404)
    
    errors = []

    if request.method == "POST":
        name = request.form.get("name")
        price = parse_price(request.form.get("price"))
        category_id = parse_int(request.form.get("category_id"))
    
        if not name:
            errors.append("Name is Required.")
        elif price is None:
            errors.append("Enter a valid price 0 or more.")
        elif category_id is None:
            errors.append("Please choose a category.")

        else : 
            try:
                update_item(item_id, category_id, name, price)
            except UniqueViolation:
                errors.append("This Category has already item with this name.")
            except ForeignKeyViolation:
                errors.append("Category Does not exists.")
            else:
                flash(f"Item {name} Updated successfully.")
                return redirect(url_for("menu.manage"))
    return render_template(
        "menu/item_edit.html",
        item=item, 
        categories=list_category(),
        form=request.form,
        errors=errors
        )

@menu_bp.route("/item/<int:item_id>/status", methods=["POST"])
@role_required("admin")
def item_status(item_id):
    make_active = request.form.get("is_active") == "1"
    if set_item_active(item_id, make_active):
        flash("Item Shown" if make_active else "Item Hidden", "success")
    else:
        flash("Item not found.", "error")
    return redirect(url_for("menu.manage"))
