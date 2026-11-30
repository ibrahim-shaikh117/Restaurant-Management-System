from flask import Blueprint, render_template, redirect, url_for, flash, abort, request
from flask_login import current_user

from app.auth.decorators import role_required
from app.kitchen.queries_kitchen import *
from app.menu.queries import list_active_items


kitchen_bp = Blueprint("kitchen", __name__, url_prefix="/kitchen")

PREVIOUS_STATUS = {"cooking": "pending", "ready": "cooking"}

@kitchen_bp.route("/")
@role_required('kitchen')
def queue():
    return render_template("kitchen/queue.html", queue=list_queue())


@kitchen_bp.route("/item/<int:order_item_id>/status", methods=["POST"])
@role_required('kitchen')
def item_status(order_item_id):
    to_status = request.form.get("to", "")
    from_status = PREVIOUS_STATUS.get(to_status)

    if from_status is None:
        flash("Invalid Status.", "error")
    elif not advance_items(order_item_id, from_status, to_status, current_user.id) :
        flash("Item was already Updated cancelled.", "error")

    return(redirect(url_for("kitchen.queue")))


@kitchen_bp.route("/menu-items/<int:menu_item_id>/unavailable", methods=["POST"])
@role_required("kitchen")
def set_unavailable(menu_item_id):
    result = mark_unavailable(menu_item_id, current_user.id)

    if result is None:
        flash("Item not found.", "error")
    elif result["cancelled"]:
        flash(
            f"{result['name']} marked unavailable. "
            f"{result['cancelled']} pending order line(s) cancelled.",
            "success",
        )
    else:
        flash(f"{result['name']} marked unavailable.", "success")

    return back_to("kitchen.queue")


@kitchen_bp.route("/unavailable")
@role_required("kitchen")
def unavailable_list():
    return render_template("kitchen/unavailable.html", items=list_unavailable())


@kitchen_bp.route("/menu-items/<int:menu_item_id>/available", methods=["POST"])
@role_required("kitchen")
def set_available(menu_item_id):
    if mark_available(menu_item_id):
        flash("Item is available again.", "success")
    else:
        flash("Item not found.", "error")

    return back_to("kitchen.unavailable_list")


def back_to(default_endpoint):
    """Return to the page the button was on (the menu page sends back=menu)."""
    if request.form.get("back") == "menu":
        return redirect(url_for("kitchen.menu"))
    return redirect(url_for(default_endpoint))


@kitchen_bp.route("/menu")
@role_required("kitchen")
def menu():
    return render_template("kitchen/menu.html", menu=list_active_items())
