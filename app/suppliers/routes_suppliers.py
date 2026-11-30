from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user

from app.auth.decorators import role_required
from app.suppliers.queries_suppliers import (
    list_suppliers,
    get_supplier,
    create_supplier,
    set_supplier_active,
    add_entry,
    list_entries,
)

suppliers_bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")

ENTRY_TYPES = ("purchase", "payment")


def parse_amount(raw):
    try:
        value = Decimal((raw or "").strip())
    except InvalidOperation:
        return None
    if not value.is_finite() or value <= 0 or value > Decimal("99999999.99"):
        return None
    return value.quantize(Decimal("0.01"))


def parse_date(raw, default):
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return default


@suppliers_bp.route("/", methods=["GET", "POST"])
@role_required("admin")
def home():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        supplies = request.form.get("supplies", "").strip()

        if not name:
            flash("Supplier name is required.", "error")
        else:
            create_supplier(name, phone, supplies)
            flash(f"Supplier {name} added.", "success")
        return redirect(url_for("suppliers.home"))

    suppliers = list_suppliers()
    total_owed = sum((s["balance"] for s in suppliers if s["is_active"]), Decimal("0"))
    return render_template(
        "suppliers/list.html", suppliers=suppliers, total_owed=total_owed
    )


@suppliers_bp.route("/<int:supplier_id>")
@role_required("admin")
def detail(supplier_id):
    supplier = get_supplier(supplier_id)
    if supplier is None:
        abort(404)
    return render_template(
        "suppliers/detail.html",
        supplier=supplier,
        entries=list_entries(supplier_id),
        today=date.today().isoformat(),
    )


@suppliers_bp.route("/<int:supplier_id>/entries", methods=["POST"])
@role_required("admin")
def new_entry(supplier_id):
    entry_type = request.form.get("entry_type", "")
    amount = parse_amount(request.form.get("amount"))
    note = request.form.get("note", "").strip()
    entry_date = parse_date(request.form.get("entry_date"), date.today())

    if entry_type not in ENTRY_TYPES:
        flash("Choose purchase or payment.", "error")
    elif amount is None:
        flash("Enter an amount greater than 0.", "error")
    elif add_entry(supplier_id, entry_type, amount, note, entry_date, current_user.id):
        flash(f"{entry_type.capitalize()} of ₹{amount} recorded.", "success")
    else:
        flash("Supplier not found or inactive.", "error")

    return redirect(url_for("suppliers.detail", supplier_id=supplier_id))


@suppliers_bp.route("/<int:supplier_id>/status", methods=["POST"])
@role_required("admin")
def status(supplier_id):
    make_active = request.form.get("is_active") == "1"
    if set_supplier_active(supplier_id, make_active):
        flash("Supplier shown." if make_active else "Supplier hidden.", "success")
    else:
        flash("Supplier not found.", "error")
    return redirect(url_for("suppliers.home"))
