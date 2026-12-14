import atexit
import os
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from flask import Flask, render_template
from flask_login import current_user

from config import Config
from extensions import csrf, db, login_manager
from models import Reminder
from routes.admin import admin_bp
from routes.analytics import analytics_bp
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.payments import payments_bp
from routes.reminders import reminders_bp
from routes.subscriptions import subscriptions_bp
from services.reminder_service import generate_reminders

_scheduler = None


def _start_scheduler(app: Flask) -> None:
    """Initialize APScheduler once to run periodic payment reminder checks."""
    global _scheduler
    if _scheduler is not None:
        return
    # Avoid running twice under Werkzeug reloader
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return

    interval_minutes = app.config.get("REMINDER_CHECK_INTERVAL_MINUTES", 60)

    def scheduled_reminder_job():
        with app.app_context():
            try:
                generate_reminders()
            except Exception:
                pass

    scheduler = BackgroundScheduler(daemon=True)
    scheduler.add_job(
        func=scheduled_reminder_job,
        trigger="interval",
        minutes=interval_minutes,
        id="subpulse_reminder_check",
        replace_existing=True,
    )
    scheduler.start()
    _scheduler = scheduler
    atexit.register(lambda: scheduler.shutdown(wait=False))


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_class)

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(subscriptions_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(reminders_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_global_context():
        unread_count = 0
        theme = "light"
        if current_user.is_authenticated:
            unread_count = Reminder.query.filter_by(
                user_id=current_user.id, is_read=False
            ).count()
            if current_user.settings and current_user.settings.theme:
                theme = current_user.settings.theme
        return {
            "unread_reminder_count": unread_count,
            "current_theme": theme,
            "app_name": app.config.get("APP_NAME", "SubPulse"),
            "current_year": datetime.now().year,
        }

    @app.errorhandler(403)
    def forbidden_error(error):
        return (
            render_template(
                "error.html",
                code=403,
                title="Access Restricted",
                message="You do not have permission to view this page.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found_error(error):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not Found",
                message="The page or subscription record you requested could not be found.",
            ),
            404,
        )

    @app.errorhandler(500)
    def internal_error(error):
        db.session.rollback()
        return (
            render_template(
                "error.html",
                code=500,
                title="Unexpected Error",
                message="Something went wrong on our end. Please try again.",
            ),
            500,
        )

    if app.config.get("ENABLE_SCHEDULER", True) and not app.config.get("TESTING", False):
        _start_scheduler(app)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
