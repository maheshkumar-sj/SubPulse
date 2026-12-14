"""Initialize the SQLite database schema, default categories, and app settings."""

from app import create_app
from extensions import db
from models import AppSetting, Category

DEFAULT_CATEGORIES = [
    ("Entertainment", "entertainment", "bi-film", "#6366f1", "Streaming video, OTT, gaming & media"),
    ("Education", "education", "bi-mortarboard", "#0ea5e9", "Online courses, learning & certifications"),
    ("Software", "software", "bi-code-square", "#8b5cf6", "Productivity suites, SaaS & developer tools"),
    ("Shopping", "shopping", "bi-bag-check", "#f59e0b", "Prime, delivery passes & retail memberships"),
    ("Music", "music", "bi-music-note-beamed", "#10b981", "Audio streaming & podcast subscriptions"),
    ("Cloud Storage", "cloud-storage", "bi-cloud-arrow-up", "#3b82f6", "Drive, backup & cloud hosting plans"),
    ("Fitness", "fitness", "bi-heart-pulse", "#ef4444", "Gym memberships, wellness & workout apps"),
    ("Other", "other", "bi-grid", "#64748b", "Miscellaneous recurring services"),
]

DEFAULT_APP_SETTINGS = [
    ("default_currency", "₹", "Default currency symbol for new users"),
    ("default_monthly_budget", "5000", "Default monthly budget threshold for new accounts"),
    ("allow_registration", "true", "Allow new users to register via /register"),
    ("reminder_scheduler_interval", "60", "Background reminder check interval (minutes)"),
]


def initialize_database(app=None) -> None:
    target_app = app or create_app()
    with target_app.app_context():
        db.create_all()

        for name, slug, icon, color, desc in DEFAULT_CATEGORIES:
            if not Category.query.filter_by(slug=slug).first():
                db.session.add(
                    Category(
                        name=name,
                        slug=slug,
                        icon=icon,
                        color=color,
                        description=desc,
                        is_system=True,
                    )
                )

        for key, value, desc in DEFAULT_APP_SETTINGS:
            if not AppSetting.query.filter_by(key=key).first():
                db.session.add(AppSetting(key=key, value=value, description=desc))

        db.session.commit()


if __name__ == "__main__":
    initialize_database()
    print("Database initialized successfully with default categories and settings.")
