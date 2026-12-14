import smtplib
from datetime import date
from email.mime.text import MIMEText
from flask import current_app

from extensions import db
from models import Reminder, Subscription, User, UserSetting


def classify_reminder_type(days_until_due: int) -> str | None:
    """Map days remaining until payment due date to a reminder classification."""
    if days_until_due < 0:
        return "overdue"
    if days_until_due == 0:
        return "due_today"
    if days_until_due == 1:
        return "1_day"
    if 2 <= days_until_due <= 3:
        return "3_day"
    if 4 <= days_until_due <= 7:
        return "7_day"
    return None


def _user_wants_reminder(settings: UserSetting | None, r_type: str) -> bool:
    if not settings:
        return True
    mapping = {
        "7_day": settings.remind_7_days,
        "3_day": settings.remind_3_days,
        "1_day": settings.remind_1_day,
        "due_today": settings.remind_due_today,
        "overdue": settings.remind_overdue,
    }
    return bool(mapping.get(r_type, True))


def _format_reminder_copy(sub: Subscription, r_type: str, days_until: int, currency: str) -> tuple[str, str]:
    amount_str = f"{currency}{sub.amount:,.2f}"
    due_str = sub.next_payment_date.strftime("%d %b %Y")
    if r_type == "overdue":
        overdue_days = abs(days_until)
        title = f"Overdue: {sub.service_name} ({overdue_days}d past due)"
        msg = (
            f"Your {sub.service_name} subscription of {amount_str} was due on {due_str} "
            f"({overdue_days} day(s) ago). Record payment or review status."
        )
    elif r_type == "due_today":
        title = f"Due Today: {sub.service_name}"
        msg = f"{sub.service_name} renewal of {amount_str} via {sub.payment_method} is due today ({due_str})."
    elif r_type == "1_day":
        title = f"Tomorrow: {sub.service_name} renewal"
        msg = f"{sub.service_name} ({amount_str}) will renew tomorrow on {due_str}."
    elif r_type == "3_day":
        title = f"In {days_until} days: {sub.service_name}"
        msg = f"Upcoming {sub.service_name} payment of {amount_str} is scheduled for {due_str}."
    else:
        title = f"In {days_until} days: {sub.service_name}"
        msg = f"Advance notice: {sub.service_name} ({amount_str}) renews on {due_str}."
    return title, msg


def send_optional_email(to_email: str, subject: str, body: str) -> bool:
    """Send reminder email only when SMTP credentials are explicitly configured."""
    mail_server = current_app.config.get("MAIL_SERVER", "").strip()
    mail_user = current_app.config.get("MAIL_USERNAME", "").strip()
    mail_pass = current_app.config.get("MAIL_PASSWORD", "").strip()
    if not (mail_server and mail_user and mail_pass):
        return False

    try:
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = current_app.config.get("MAIL_DEFAULT_SENDER", mail_user)
        msg["To"] = to_email

        port = current_app.config.get("MAIL_PORT", 587)
        with smtplib.SMTP(mail_server, port, timeout=10) as server:
            if current_app.config.get("MAIL_USE_TLS", True):
                server.starttls()
            server.login(mail_user, mail_pass)
            server.send_message(msg)
        return True
    except Exception:
        return False


def generate_reminders(user_id: int | None = None) -> int:
    """Scan active subscriptions and create non-duplicate reminders for upcoming/overdue bills."""
    today = date.today()
    query = Subscription.query.filter_by(status="Active")
    if user_id is not None:
        query = query.filter_by(user_id=user_id)

    subscriptions = query.all()
    created_count = 0

    for sub in subscriptions:
        if not sub.next_payment_date:
            continue
        days_until = (sub.next_payment_date - today).days
        r_type = classify_reminder_type(days_until)
        if not r_type:
            continue

        user = db.session.get(User, sub.user_id)
        if not user or not user.is_active_account:
            continue

        settings = user.settings
        if not _user_wants_reminder(settings, r_type):
            continue

        exists = Reminder.query.filter_by(
            user_id=sub.user_id,
            subscription_id=sub.id,
            reminder_type=r_type,
            due_date=sub.next_payment_date,
        ).first()
        if exists:
            continue

        currency = user.currency_symbol
        title, message = _format_reminder_copy(sub, r_type, days_until, currency)

        email_sent = False
        if settings and settings.email_reminders_enabled:
            email_sent = send_optional_email(user.email, f"[SubPulse] {title}", message)

        reminder = Reminder(
            user_id=sub.user_id,
            subscription_id=sub.id,
            reminder_type=r_type,
            title=title,
            message=message,
            due_date=sub.next_payment_date,
            is_read=False,
            email_sent=email_sent,
        )
        db.session.add(reminder)
        created_count += 1

    if created_count > 0:
        db.session.commit()
    return created_count
