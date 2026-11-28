from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, redirect, request, url_for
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
        ActivityLog,
        Attendance,
        ChecklistItem,
        ChecklistReport,
        Equipment,
        IncidentReport,
        MemberIdSequence,
        ScheduleAssignment,
        ScheduleEvent,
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
    from app.cli import (
        create_admin_command,
        create_user_command,
        reset_db_command,
        seed_demo_command,
    )
    from app.routes.admin import admin_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(login_bp)
    app.register_blueprint(admin_bp)
    app.cli.add_command(create_admin_command)
    app.cli.add_command(create_user_command)
    app.cli.add_command(reset_db_command)
    app.cli.add_command(seed_demo_command)

    from app.utils import format_pht, time_ago

    app.jinja_env.filters["ph_time"] = format_pht
    app.jinja_env.filters["time_ago"] = time_ago

    @app.context_processor
    def inject_nav_counts():
        """Counts the sidebar needs: open incidents (admins) and unread notices."""
        if not current_user.is_authenticated:
            return {"open_incident_count": 0, "unread_notifications": 0}

        from app.models import IncidentReport, Notification

        unread = db.session.scalar(
            db.select(db.func.count(Notification.notification_id)).where(
                Notification.user_id == current_user.id,
                Notification.is_read.is_(False),
            )
        ) or 0

        open_incidents = 0
        if current_user.is_admin:
            open_incidents = db.session.scalar(
                db.select(db.func.count(IncidentReport.report_id)).where(
                    IncidentReport.is_resolved.is_(False)
                )
            ) or 0

        return {
            "open_incident_count": open_incidents,
            "unread_notifications": unread,
        }

    @app.before_request
    def require_login():
        if current_user.is_authenticated:
            return None

        endpoint = request.endpoint
        if endpoint is None or endpoint == "static" or endpoint.startswith("login."):
            return None

        return login_manager.unauthorized()

    # Accounts an admin created get a temporary password. Until the member
    # picks their own, everything redirects to the password page.
    password_route = "main.account_password"
    password_exempt = {"static", "login.logout", "main.avatar", password_route}

    @app.before_request
    def require_own_password():
        if not current_user.is_authenticated:
            return None
        if not getattr(current_user, "must_change_password", False):
            return None

        endpoint = request.endpoint or ""
        if endpoint in password_exempt:
            return None

        return redirect(url_for(password_route))

    return app
