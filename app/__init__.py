import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to continue."
    login_manager.login_message_category = "warning"

    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    from app.auth import auth_bp
    from app.dashboard import dashboard_bp
    from app.inquiries import inquiries_bp
    from app.quotations import quotations_bp
    from app.jobs import jobs_bp
    from app.invoices import invoices_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(inquiries_bp)
    app.register_blueprint(quotations_bp)
    app.register_blueprint(jobs_bp)
    app.register_blueprint(invoices_bp)

    from datetime import datetime

    @app.context_processor
    def inject_globals():
        return {"now": datetime.utcnow(), "vat_rate": app.config["VAT_RATE"]}

    return app
