from datetime import datetime, date, timezone
from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db, login_manager


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    phone = db.Column(db.String(30), nullable=True)
    bio = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_login_at = db.Column(db.DateTime, nullable=True)

    subscriptions = db.relationship(
        "Subscription",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    payments = db.relationship(
        "PaymentHistory",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    reminders = db.relationship(
        "Reminder",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    settings = db.relationship(
        "UserSetting",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        CheckConstraint("role IN ('user', 'admin')", name="ck_user_role"),
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_active(self) -> bool:
        return self.is_active_account

    @property
    def currency_symbol(self) -> str:
        if self.settings and self.settings.currency_symbol:
            return self.settings.currency_symbol
        return "₹"

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str):
    if not user_id:
        return None
    return db.session.get(User, int(user_id))


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(80), unique=True, nullable=False)
    icon = db.Column(db.String(60), nullable=False, default="bi-grid")
    color = db.Column(db.String(20), nullable=False, default="#6366f1")
    description = db.Column(db.String(255), nullable=True)
    is_system = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    subscriptions = db.relationship(
        "Subscription", back_populates="category", lazy="dynamic"
    )

    def __repr__(self) -> str:
        return f"<Category {self.name}>"


class Subscription(db.Model):
    __tablename__ = "subscriptions"

    BILLING_FREQUENCIES = (
        "Daily",
        "Weekly",
        "Monthly",
        "Quarterly",
        "Half-yearly",
        "Yearly",
    )
    STATUSES = ("Active", "Paused", "Cancelled", "Expired")
    USAGE_LEVELS = ("Daily", "Weekly", "Rarely", "Unused")
    PAYMENT_METHODS = (
        "UPI",
        "Credit Card",
        "Debit Card",
        "Net Banking",
        "Auto-Debit",
        "Wallet",
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    service_name = db.Column(db.String(120), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    billing_frequency = db.Column(db.String(20), nullable=False, default="Monthly")
    start_date = db.Column(db.Date, nullable=False, default=date.today)
    next_payment_date = db.Column(db.Date, nullable=False, index=True)
    previous_payment_date = db.Column(db.Date, nullable=True)
    payment_method = db.Column(db.String(50), nullable=False, default="UPI")
    status = db.Column(db.String(20), nullable=False, default="Active", index=True)
    notes = db.Column(db.Text, nullable=True)
    service_logo = db.Column(db.String(255), nullable=True)
    usage_frequency = db.Column(db.String(20), nullable=False, default="Weekly")
    last_used_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="subscriptions")
    category = db.relationship("Category", back_populates="subscriptions")
    payments = db.relationship(
        "PaymentHistory",
        back_populates="subscription",
        cascade="all, delete-orphan",
        lazy="dynamic",
        order_by="PaymentHistory.payment_date.desc()",
    )
    reminders = db.relationship(
        "Reminder",
        back_populates="subscription",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_subscription_amount_non_negative"),
        CheckConstraint(
            "billing_frequency IN ('Daily', 'Weekly', 'Monthly', 'Quarterly', 'Half-yearly', 'Yearly')",
            name="ck_subscription_frequency",
        ),
        CheckConstraint(
            "status IN ('Active', 'Paused', 'Cancelled', 'Expired')",
            name="ck_subscription_status",
        ),
        CheckConstraint(
            "usage_frequency IN ('Daily', 'Weekly', 'Rarely', 'Unused')",
            name="ck_subscription_usage",
        ),
    )

    @property
    def monthly_cost(self) -> float:
        from services.billing import calculate_monthly_equivalent

        return calculate_monthly_equivalent(self.amount, self.billing_frequency)

    @property
    def yearly_cost(self) -> float:
        from services.billing import calculate_yearly_equivalent

        return calculate_yearly_equivalent(self.amount, self.billing_frequency)

    @property
    def days_until_due(self) -> int:
        return (self.next_payment_date - date.today()).days

    @property
    def due_badge(self) -> dict:
        if self.status != "Active":
            return {"label": self.status, "class": "secondary"}
        days = self.days_until_due
        if days < 0:
            return {"label": f"Overdue ({abs(days)}d)", "class": "danger"}
        if days == 0:
            return {"label": "Due Today", "class": "danger"}
        if days <= 3:
            return {"label": f"In {days}d", "class": "warning"}
        if days <= 7:
            return {"label": f"In {days}d", "class": "info"}
        return {"label": f"In {days}d", "class": "success"}

    def __repr__(self) -> str:
        return f"<Subscription {self.service_name} ({self.amount}/{self.billing_frequency})>"


class PaymentHistory(db.Model):
    __tablename__ = "payment_history"

    PAYMENT_STATUSES = ("Paid", "Pending", "Overdue", "Failed")

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subscription_id = db.Column(
        db.Integer,
        db.ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount = db.Column(db.Float, nullable=False)
    payment_date = db.Column(db.Date, nullable=False, index=True)
    due_date = db.Column(db.Date, nullable=True)
    payment_method = db.Column(db.String(50), nullable=False, default="UPI")
    payment_status = db.Column(db.String(20), nullable=False, default="Paid")
    transaction_ref = db.Column(db.String(80), nullable=True)
    notes = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="payments")
    subscription = db.relationship("Subscription", back_populates="payments")

    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_payment_amount_non_negative"),
        CheckConstraint(
            "payment_status IN ('Paid', 'Pending', 'Overdue', 'Failed')",
            name="ck_payment_status",
        ),
    )

    def __repr__(self) -> str:
        return f"<PaymentHistory sub={self.subscription_id} {self.amount} {self.payment_status}>"


class Reminder(db.Model):
    __tablename__ = "reminders"

    REMINDER_TYPES = ("7_day", "3_day", "1_day", "due_today", "overdue")

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subscription_id = db.Column(
        db.Integer,
        db.ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reminder_type = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    due_date = db.Column(db.Date, nullable=False, index=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    email_sent = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", back_populates="reminders")
    subscription = db.relationship("Subscription", back_populates="reminders")

    __table_args__ = (
        CheckConstraint(
            "reminder_type IN ('7_day', '3_day', '1_day', 'due_today', 'overdue')",
            name="ck_reminder_type",
        ),
    )

    @property
    def severity_class(self) -> str:
        mapping = {
            "overdue": "danger",
            "due_today": "danger",
            "1_day": "warning",
            "3_day": "warning",
            "7_day": "info",
        }
        return mapping.get(self.reminder_type, "secondary")

    def __repr__(self) -> str:
        return f"<Reminder {self.reminder_type} sub={self.subscription_id}>"


class UserSetting(db.Model):
    __tablename__ = "user_settings"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    theme = db.Column(db.String(10), nullable=False, default="light")
    currency_symbol = db.Column(db.String(5), nullable=False, default="₹")
    monthly_budget = db.Column(db.Float, nullable=False, default=5000.0)
    email_reminders_enabled = db.Column(db.Boolean, nullable=False, default=False)
    remind_7_days = db.Column(db.Boolean, nullable=False, default=True)
    remind_3_days = db.Column(db.Boolean, nullable=False, default=True)
    remind_1_day = db.Column(db.Boolean, nullable=False, default=True)
    remind_due_today = db.Column(db.Boolean, nullable=False, default=True)
    remind_overdue = db.Column(db.Boolean, nullable=False, default=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    user = db.relationship("User", back_populates="settings")

    __table_args__ = (
        CheckConstraint("theme IN ('light', 'dark')", name="ck_user_theme"),
        CheckConstraint("monthly_budget >= 0", name="ck_monthly_budget_non_negative"),
    )

    def __repr__(self) -> str:
        return f"<UserSetting user={self.user_id} theme={self.theme}>"


class AppSetting(db.Model):
    """System-wide settings manageable from the Admin Dashboard."""

    __tablename__ = "app_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False)
    value = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utcnow, onupdate=utcnow
    )

    def __repr__(self) -> str:
        return f"<AppSetting {self.key}={self.value}>"
