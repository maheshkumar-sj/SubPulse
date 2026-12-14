from datetime import date, timedelta
from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from models import PaymentHistory, Reminder, Subscription
from services.billing import compute_subscription_metrics
from services.insights import build_subscription_insights
from services.reminder_service import generate_reminders

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("admin.admin_dashboard"))
        return redirect(url_for("dashboard.user_dashboard"))
    return render_template("index.html")


@dashboard_bp.route("/dashboard")
@login_required
def user_dashboard():
    # Ensure reminders are fresh on dashboard load
    generate_reminders(user_id=current_user.id)

    subscriptions = (
        Subscription.query.filter_by(user_id=current_user.id)
        .order_by(Subscription.next_payment_date.asc())
        .all()
    )
    payments = (
        PaymentHistory.query.filter_by(user_id=current_user.id)
        .order_by(PaymentHistory.payment_date.desc(), PaymentHistory.id.desc())
        .all()
    )

    metrics = compute_subscription_metrics(subscriptions)
    monthly_budget = (
        current_user.settings.monthly_budget if current_user.settings else 5000.0
    )
    insights = build_subscription_insights(
        current_user.id, subscriptions, payments, monthly_budget=monthly_budget
    )

    unread_reminders = (
        Reminder.query.filter_by(user_id=current_user.id, is_read=False)
        .order_by(Reminder.due_date.asc())
        .limit(5)
        .all()
    )

    recent_transactions = payments[:6]
    upcoming_renewals = metrics["upcoming_subs"][:6]

    # Category summary for mini dashboard breakdown
    cat_totals = {}
    for s in subscriptions:
        if s.status == "Active":
            cname = s.category.name if s.category else "Other"
            cat_totals[cname] = round(cat_totals.get(cname, 0.0) + s.monthly_cost, 2)

    return render_template(
        "dashboard.html",
        metrics=metrics,
        insights=insights,
        recent_transactions=recent_transactions,
        upcoming_renewals=upcoming_renewals,
        unread_reminders=unread_reminders,
        cat_totals=cat_totals,
        today=date.today(),
    )
