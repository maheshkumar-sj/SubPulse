from collections import defaultdict
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

from flask import Blueprint, Response, jsonify, render_template, request
from flask_login import current_user, login_required

from models import Category, PaymentHistory, Subscription
from services.billing import compute_subscription_metrics
from services.insights import build_subscription_insights
from services.report_service import (
    export_dataframe_csv,
    generate_expense_pdf,
    payments_to_dataframe,
    subscriptions_to_dataframe,
)

analytics_bp = Blueprint("analytics", __name__)


def _parse_date(val: str) -> date | None:
    if not val:
        return None
    try:
        return datetime.strptime(val.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _filter_user_records(category_id: str, start_str: str, end_str: str):
    start_d = _parse_date(start_str)
    end_d = _parse_date(end_str)

    sub_q = Subscription.query.filter_by(user_id=current_user.id)
    if category_id.isdigit():
        sub_q = sub_q.filter_by(category_id=int(category_id))
    subscriptions = sub_q.order_by(Subscription.amount.desc()).all()

    sub_ids = [s.id for s in subscriptions]
    pay_q = PaymentHistory.query.filter_by(user_id=current_user.id)
    if category_id.isdigit():
        if sub_ids:
            pay_q = pay_q.filter(PaymentHistory.subscription_id.in_(sub_ids))
        else:
            pay_q = pay_q.filter(PaymentHistory.id == -1)
    if start_d:
        pay_q = pay_q.filter(PaymentHistory.payment_date >= start_d)
    if end_d:
        pay_q = pay_q.filter(PaymentHistory.payment_date <= end_d)

    payments = pay_q.order_by(PaymentHistory.payment_date.desc()).all()
    return subscriptions, payments


@analytics_bp.route("/analytics")
@login_required
def analytics_page():
    categories = Category.query.order_by(Category.name.asc()).all()
    subscriptions = Subscription.query.filter_by(user_id=current_user.id).all()
    payments = (
        PaymentHistory.query.filter_by(user_id=current_user.id)
        .order_by(PaymentHistory.payment_date.desc())
        .all()
    )

    metrics = compute_subscription_metrics(subscriptions)
    monthly_budget = (
        current_user.settings.monthly_budget if current_user.settings else 5000.0
    )
    insights = build_subscription_insights(
        current_user.id, subscriptions, payments, monthly_budget=monthly_budget
    )

    # Upcoming 30-day payment calendar events
    today = date.today()
    calendar_events = sorted(
        [
            {
                "date": s.next_payment_date,
                "day": s.next_payment_date.strftime("%d"),
                "month": s.next_payment_date.strftime("%b %Y"),
                "weekday": s.next_payment_date.strftime("%a"),
                "service_name": s.service_name,
                "amount": s.amount,
                "category": s.category.name if s.category else "Other",
                "badge": s.due_badge,
            }
            for s in subscriptions
            if s.status == "Active" and s.next_payment_date <= today + timedelta(days=45)
        ],
        key=lambda x: x["date"],
    )

    return render_template(
        "analytics.html",
        categories=categories,
        subscriptions=subscriptions,
        metrics=metrics,
        insights=insights,
        calendar_events=calendar_events,
    )


@analytics_bp.route("/api/analytics/data")
@login_required
def analytics_data_api():
    category_id = request.args.get("category_id", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    subscriptions, payments = _filter_user_records(category_id, start_date, end_date)
    active_subs = [s for s in subscriptions if s.status == "Active"]

    # 1. Monthly Expense Chart (last 6 months Paid + current commitment)
    today = date.today()
    month_labels = []
    month_paid_totals = []
    month_projected_totals = []
    current_commitment = round(sum(s.monthly_cost for s in active_subs), 2)

    for i in range(5, -1, -1):
        m_start = (today.replace(day=1) - relativedelta(months=i))
        m_end = (m_start + relativedelta(months=1)) - timedelta(days=1)
        label = m_start.strftime("%b %Y")
        paid_sum = round(
            sum(
                p.amount
                for p in payments
                if p.payment_status == "Paid" and m_start <= p.payment_date <= m_end
            ),
            2,
        )
        month_labels.append(label)
        month_paid_totals.append(paid_sum)
        month_projected_totals.append(current_commitment)

    # 2. Yearly Spending Chart (next 12 months cumulative & per-quarter/month projection)
    yearly_labels = []
    yearly_values = []
    running = 0.0
    for i in range(12):
        m_date = today.replace(day=1) + relativedelta(months=i)
        yearly_labels.append(m_date.strftime("%b"))
        running = round(running + current_commitment, 2)
        yearly_values.append(running)

    # 3. Category-wise Expense Pie Chart
    cat_map = defaultdict(float)
    cat_colors = {}
    for s in active_subs:
        cname = s.category.name if s.category else "Other"
        cat_map[cname] += s.monthly_cost
        cat_colors[cname] = s.category.color if s.category else "#6366f1"

    category_labels = list(cat_map.keys())
    category_values = [round(v, 2) for v in cat_map.values()]
    category_palette = [cat_colors[k] for k in category_labels]

    # 4. Subscription Cost Comparison (top 10 active subs by monthly cost)
    top_subs = sorted(active_subs, key=lambda s: s.monthly_cost, reverse=True)[:10]
    comparison_labels = [s.service_name for s in top_subs]
    comparison_monthly = [s.monthly_cost for s in top_subs]
    comparison_yearly = [s.yearly_cost for s in top_subs]

    # 5. Payment History Status Distribution & Timeline
    status_counts = defaultdict(float)
    for p in payments:
        status_counts[p.payment_status] += p.amount

    return jsonify(
        {
            "monthly": {
                "labels": month_labels,
                "paid": month_paid_totals,
                "commitment": month_projected_totals,
            },
            "yearly": {
                "labels": yearly_labels,
                "cumulative": yearly_values,
                "monthly_baseline": [current_commitment] * 12,
            },
            "category": {
                "labels": category_labels,
                "values": category_values,
                "colors": category_palette,
            },
            "comparison": {
                "labels": comparison_labels,
                "monthly": comparison_monthly,
                "yearly": comparison_yearly,
            },
            "payment_status": {
                "labels": list(status_counts.keys()) or ["Paid"],
                "values": [round(v, 2) for v in status_counts.values()] or [0],
            },
        }
    )


@analytics_bp.route("/reports")
@login_required
def reports_page():
    report_type = request.args.get("report_type", "monthly").strip()
    category_id = request.args.get("category_id", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    today = date.today()
    if not start_date and not end_date:
        if report_type == "monthly":
            start_date = today.replace(day=1).isoformat()
            end_date = today.isoformat()
        elif report_type == "yearly":
            start_date = today.replace(month=1, day=1).isoformat()
            end_date = today.isoformat()

    subscriptions, payments = _filter_user_records(category_id, start_date, end_date)
    metrics = compute_subscription_metrics(subscriptions)
    categories = Category.query.order_by(Category.name.asc()).all()

    paid_in_period = round(
        sum(p.amount for p in payments if p.payment_status == "Paid"), 2
    )

    return render_template(
        "reports.html",
        subscriptions=subscriptions,
        payments=payments,
        metrics=metrics,
        categories=categories,
        paid_in_period=paid_in_period,
        filters={
            "report_type": report_type,
            "category_id": category_id,
            "start_date": start_date,
            "end_date": end_date,
        },
    )


@analytics_bp.route("/reports/export/csv")
@login_required
def export_csv():
    scope = request.args.get("scope", "subscriptions").strip()
    category_id = request.args.get("category_id", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    subscriptions, payments = _filter_user_records(category_id, start_date, end_date)

    if scope == "payments":
        df = payments_to_dataframe(payments)
        filename = f"subpulse_payments_{date.today().isoformat()}.csv"
    else:
        df = subscriptions_to_dataframe(subscriptions)
        filename = f"subpulse_subscriptions_{date.today().isoformat()}.csv"

    csv_bytes = export_dataframe_csv(df)
    return Response(
        csv_bytes,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@analytics_bp.route("/reports/export/pdf")
@login_required
def export_pdf():
    report_type = request.args.get("report_type", "monthly").strip()
    category_id = request.args.get("category_id", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    subscriptions, payments = _filter_user_records(category_id, start_date, end_date)
    metrics = compute_subscription_metrics(subscriptions)

    period_label = (
        f"{start_date or 'Beginning'} to {end_date or 'Present'} ({report_type.title()} View)"
    )
    title = (
        "Yearly Subscription Expense Report"
        if report_type == "yearly"
        else "Monthly Subscription Expense Report"
    )

    pdf_bytes = generate_expense_pdf(
        current_user,
        subscriptions,
        payments,
        metrics,
        report_title=title,
        period_label=period_label,
    )
    filename = f"subpulse_{report_type}_report_{date.today().isoformat()}.pdf"
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
