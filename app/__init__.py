from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, request
from flask_login import current_user

load_dotenv()

from config import Config
from app.extensions import csrf, db, login_manager, migrate


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    # Import model definitions to register the Flask-Login user loader and database tables.
    from app.models import (  # noqa: F401
        Attendance,
        ChecklistItem,
        Equipment,
        ScheduleCue,
        User,
    )

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = "login.index"
    login_manager.login_message = "Please sign in to view this page."
    csrf.init_app(app)

    from app.routes.main import main_bp
    from app.routes.login import login_bp
    from app.routes.admin import admin_bp, create_admin_command
    from app.cli import seed_demo_command

    app.register_blueprint(main_bp)
    app.register_blueprint(login_bp)
    app.register_blueprint(admin_bp)
    app.cli.add_command(create_admin_command)
    app.cli.add_command(seed_demo_command)

    @app.before_request
    def require_login():
        if current_user.is_authenticated:
            return None

        endpoint = request.endpoint
        if endpoint is None or endpoint == "static" or endpoint.startswith("login."):
            return None

        return login_manager.unauthorized()

    return app
