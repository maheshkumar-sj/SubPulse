import os
from datetime import timedelta
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

load_dotenv(os.path.join(BASE_DIR, ".env"))


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "subpulse-dev-secret-key-2026-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(INSTANCE_DIR, 'subscription_tracker.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Security & Sessions
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)

    # Scheduler
    REMINDER_CHECK_INTERVAL_MINUTES = int(
        os.environ.get("REMINDER_CHECK_INTERVAL_MINUTES", 60)
    )
    ENABLE_SCHEDULER = True

    # Optional SMTP Configuration (works only when credentials are configured)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "True").lower() == "true"
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@subpulse.local")

    # App Defaults
    APP_NAME = "SubPulse"
    APP_FULL_NAME = "Subscription and Recurring Payment Tracker"
    DEFAULT_CURRENCY = "₹"


class TestingConfig(Config):
    """Configuration used during automated testing."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    ENABLE_SCHEDULER = False
