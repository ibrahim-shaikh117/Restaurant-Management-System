from flask import Blueprint, redirect, render_template, request, url_for,flash 
from app.auth.queries import admin_exist
from app.db import get_conn
from psycopg.errors import UniqueViolation
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_required, current_user, login_user, logout_user

from app.auth.decorators import role_required
from app.auth.queries import (admin_exist, get_user_by_username, create_staff, list_staff, set_staff_active)
from app.models import User

auth = Blueprint("auth", __name__)

ROLE_HOME = {
    "admin": "dashboard.home",
    "waiter": "orders.floor",
    "kitchen": "kitchen.queue",
}

def is_safe_next(target):
    return (
        bool(target) 
        and target.startswith("/") 
        and not target.startswith("//") 
        and "\\" not in target
    )


@auth.route("/")
def home():
        return render_template("home.html")


# Admin Info for login - Username: ib_shaikh117 password: shaikh123
# Waiter Info for login - Username: ali password: waiter123
# Admin Info for login - Username: sara password: kitchen123

@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(ROLE_HOME[current_user.role]))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        row = get_user_by_username(username)

        if row is None or not check_password_hash(row["password_hash"], password):
            flash("Invalid Username or Password.", "error")
        elif not row["is_active"]:
            flash("This Account is deactivated, please contact the owner", "error")
        else: 
            login_user(User(row))
            next_url = request.args.get("next")
            if is_safe_next(next_url):
                return redirect(next_url)
            return redirect(url_for(ROLE_HOME[row["role"]]))
        
    return render_template("login.html")

@auth.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@auth.route("/register", methods=["GET", "POST"])
def register():
    if admin_exist():
        flash("Admin already exists. Please Log in..", "info")
        return redirect(url_for("auth.login"))

    errors = []

    if request.method == "POST":
        restaurant_name = request.form.get("restaurant_name", "").strip()
        owner = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_pass = request.form.get("confirm_password", "")

        if password != confirm_pass:
            errors.append("Password and Confirm Password Should be Same.")

        if len(password) < 6:
            errors.append("Password length must be at least 6.")

        if not (
            restaurant_name and owner and username and password and confirm_pass
        ):
            errors.append("All fields are required.")

        if not errors:
            try:
                with get_conn() as conn:
                    conn.execute(
                        "INSERT INTO users (username, full_name, password_hash, role) "
                        "VALUES (%s, %s, %s, 'admin')",
                        (username, owner, generate_password_hash(password)),
                    )
                    conn.execute(
                        "INSERT INTO restaurant_settings (id, restaurant_name) VALUES (1, %s) "
                        "ON CONFLICT (id) DO UPDATE SET restaurant_name = EXCLUDED.restaurant_name",
                        (restaurant_name,),
                    )
            except UniqueViolation:
                errors.append("Username already exists.")
            else:
                flash("Registration successful! Please log in.", "success")
                return redirect(url_for("auth.login"))

    return render_template("register.html", errors=errors)


# -------Landing pages Url

@auth.route("/admin")
@role_required("admin")
def admin_home():
    return render_template(
        "role_home.html",
        emoji = "📊",
        title = "Admin Home",
        message = "The Dashbord is comming Soon"
    )

@auth.route("/waiter")
@role_required("waiter")
def waiter_home():
    return render_template(
        "role_home.html",
        emoji="🧾",
        title="Waiter Home",
        message="Taking Order Will Appear here"
    )

@auth.route("/kitchen")
@role_required("kitchen")
def kitchen_home():
    return render_template(
        "role_home.html",
        emoji="👨‍🍳",
        title="Kitchen Home",
        message="The Order queue will appear here"
    )


# -------Staff Management  (Admin Only)
@auth.route("/admin/staff", methods=["GET", "POST"])
@role_required('admin')
def staff():
    errors = []

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "").strip()

        if not (full_name and username and password):
            errors.append("All fields are required.")
        if len(password) < 6 :
            errors.append("Password length must be at least 6.")
        if role not in ("waiter", "kitchen"):
            errors.append("Enter a valid role. ")

        if not errors:
            try: 
                create_staff(
                    username, 
                    full_name, 
                    generate_password_hash(password),
                    role,
                    current_user.id
                )
            except UniqueViolation:
                errors.append("Username already taken.")
            else:
                flash(f"{full_name} Account created Successfully.")
                return redirect(url_for("auth.staff"))
    return render_template("admin-staff.html", 
                           errors=errors, 
                           staff = list_staff(), 
                           form=request.form)

@auth.route("/admin/staff/<int:user_id>/status", methods = ["POST"])
@role_required("admin")
def staff_status(user_id):
    make_active = request.form.get("is_active") == "1"

    if set_staff_active(user_id, make_active):
        flash("Account activated" if make_active else "Account deactivated", "success")

    else:
        flash("Staff Account not found.", "error")

    return redirect(url_for("auth.staff"))
