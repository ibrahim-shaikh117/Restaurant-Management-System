from flask import Blueprint, render_template, redirect, request, url_for, abort, flash
from decimal import Decimal, InvalidOperation
from flask_login import current_user
from psycopg.errors import UniqueViolation
from datetime import date, timedelta

from app.auth.decorators import role_required

from app.menu.routes import parse_price
from app.orders.queries_orders import get_order_item, get_subtotal, get_order
from app.billing.queries_billing import (
    BillError,
    bills_summary,
    count_unserved,
    create_bill,
    get_bill,
    get_bill_id_for_order,
    get_bill_lines,
    get_settings,
    list_bills,
    mark_paid,
    save_settings,
)

billing_bp = Blueprint("billing", __name__, url_prefix="/billing")

PAYMENT_METHODS = ("cash", "card", "upi")


def parse_percent(raw):
    try:
        value = Decimal((raw or "").strip())
    except InvalidOperation:
        return None
    if not value.is_finite() or value < 0 or value > 100:
        return None
    return value.quantize(Decimal("0.01"))


def parse_date(raw, default):
    try:
        return date.fromisoformat(raw)
    except (TypeError, ValueError):
        return default

# ------------- Bills List ---------

@billing_bp.route("/")
@role_required("admin")
def bills():
    today = date.today()
    start = parse_date(request.args.get("from"), today)
    end = parse_date(request.args.get("to"), today)
    if end < start:
        start, end = end, start

    end_exclusive = end + timedelta(days= 1)
    return render_template(
        "billing/bills.html",
        bills= list_bills(start, end_exclusive),
        summary= bills_summary(start, end_exclusive),
        start=start, end=end
    )

# ------------------Create bill --------------

@billing_bp.route("/order/<int:order_id>/new", methods=["GET", "POST"])
@role_required('admin')
def new_bill(order_id):
    order = get_order(order_id)
    if order is None:
        abort(404)

    existing = get_bill_id_for_order(order_id)
    if existing:
        return redirect(url_for("billing.view_bill", bill_id=existing))

    if order["status"] != "open":
        flash("This Order is not open, so it can't be billed.", "error")
        return redirect(url_for("orders.open_list"))

    if request.method == "POST":
        discount = parse_price(request.form.get("discount") or "0")
        tax_percent = parse_percent(request.form.get("tax_percent"))

        if discount is None:
            flash("Enter a valid discount.(0 or more)", "error")
        elif tax_percent is None:
            flash("Enter a valid Tax percentage. Tax must be between 0 and 100", "error")
        else:
            try:
                bill_id = create_bill(order_id, discount, tax_percent, current_user.id)
            except BillError as e:
                flash(str(e), "error")
            except UniqueViolation:
                existing = get_bill_id_for_order(order_id)
                if existing:
                    return redirect(url_for("billing.view_bill", bill_id=existing))
                flash("Couldn't Create bill. Please try again.", "error")
            else:
                return redirect(url_for("billing.view_bill", bill_id=bill_id))

        return redirect(url_for("billing.new_bill", order_id=order_id)) 
    return render_template(
        "billing/new_bill.html",
        order=order,
        items=get_order_item(order_id),
        subtotal=get_subtotal(order_id),
        unserved=count_unserved(order_id),
        settings=get_settings(),
    )


# ---------------- View / pay -------


@billing_bp.route("/<int:bill_id>")
@role_required("admin")
def view_bill(bill_id):
    bill = get_bill(bill_id)
    if bill is None:
        abort(404)

    return render_template("billing/bill.html",
                           bill=bill,
                           lines=get_bill_lines(bill["order_id"]),
                           settings=get_settings(),
                           methods=PAYMENT_METHODS,
                           )

@billing_bp.route("/<int:bill_id>/pay", methods=["POST"])
@role_required("admin")
def pay_bill(bill_id):
    method = request.form.get("payment_method", "")

    if method not in PAYMENT_METHODS:
        flash("Choose a payment method.", "error")
    elif mark_paid(bill_id, method):
        flash("Payment recorded. Table is free again.", "success")
    else:
        flash("Bill was already paid", "error")

    return redirect(url_for("billing.view_bill", bill_id=bill_id))


# -------------- Settings -------
@billing_bp.route("/settings", methods=["GET", "POST"])
@role_required("admin")
def settings():
    if request.method == "POST":
        name = request.form.get("restaurant_name", "").strip()
        address = request.form.get("address", "").strip()
        phone = request.form.get("phone", "").strip()
        tax_percent = parse_percent(request.form.get("default_tax_percent"))

        if not name :
            flash("Restaurant name is required.", "error")
        elif tax_percent is None:
            flash("Tax Percent must be a number between 0 and 100", "error")
        else:
            save_settings(name, address, phone, tax_percent)
            flash("Setting saved.", "success")
        return redirect(url_for("billing.settings"))
    
    return render_template("billing/settings.html", settings=get_settings())
