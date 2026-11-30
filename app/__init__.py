import os 
from flask import Flask, render_template
from dotenv import load_dotenv

#Blueprints
from app.auth.auth_bp import auth
from app.menu.routes import menu_bp
from app.orders.routes_orders import orders_bp
from app.kitchen.routes_kitchen import kitchen_bp
from app.billing.routes_billing import billing_bp
from app.dashboard.routes_dashboard import dashboard_bp
from app.suppliers.routes_suppliers import suppliers_bp

from app.extensions import login_manager

from app.models import User
from app.auth.queries import get_user_by_id


load_dotenv()

def create_app():
    app = Flask(__name__)
    app.secret_key = os.environ["SECRET_KEY"]

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    app.register_blueprint(auth)
    app.register_blueprint(menu_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(kitchen_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(suppliers_bp)


    @login_manager.user_loader
    def load_user(user_id):
        row = get_user_by_id(user_id)
        if row and row["is_active"]:
            return User(row)
        return None

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("403.html"), 403

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
