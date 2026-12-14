from datetime import date, datetime, timedelta
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import PaymentHistory, Reminder, Subscription
from services.billing import advance_next_payment_date
from services.reminder_service import generate_reminders

payments_bp = Blueprint("payments", __name__)


def _parse_date(val: str, default: date) -> date:
    if not val:
        return default
    try:
        return datetime.strptime(val.strip(), "%Y-%m-%d").date()
    except ValueError:
        return default


@payments_bp.route("/payments")
@login_required
def payment_history():
    status_filter = request.args.get("status", "").strip()
    sub_filter = request.args.get("subscription_id", "").strip()

    query = PaymentHistory.query.filter_by(user_id=current_user.id)
    if status_filter in PaymentHistory.PAYMENT_STATUSES:
        query = query.filter_by(payment_status=status_filter)
    if sub_filter.isdigit():
        query = query.filter_by(subscription_id=int(sub_filter))

    payments = query.order_by(
        PaymentHistory.payment_date.desc(), PaymentHistory.id.desc()
    ).all()
    user_subs = (
        Subscription.query.filter_by(user_id=current_user.id)
        .order_by(Subscription.service_name.asc())
        .all()
    )

    total_paid = round(
        sum(p.amount for p in payments if p.payment_status == "Paid"), 2
    )
    total_pending = round(
        sum(p.amount for p in payments if p.payment_status in ("Pending", "Overdue")), 2
    )

    return render_template(
        "payment_history.html",
        payments=payments,
        user_subs=user_subs,
        total_paid=total_paid,
        total_pending=total_pending,
        status_filter=status_filter,
        sub_filter=sub_filter,
        statuses=PaymentHistory.PAYMENT_STATUSES,
        today=date.today().isoformat(),
    )


@payments_bp.route("/upcoming-payments")
@login_required
def upcoming_payments():
    today = date.today()
    horizon_30 = today + timedelta(days=30)

    active_subs = (
        Subscription.query.filter_by(user_id=current_user.id, status="Active")
        .order_by(Subscription.next_payment_date.asc())
        .all()
    )

    overdue = [s for s in active_subs if s.next_payment_date < today]
    due_7_days = [
        s for s in active_subs if today <= s.next_payment_date <= today + timedelta(days=7)
    ]
    due_30_days = [
        s
        for s in active_subs
        if today + timedelta(days=7) < s.next_payment_date <= horizon_30
    ]
    later = [s for s in active_subs if s.next_payment_date > horizon_30]

    total_next_30 = round(
        sum(s.amount for s in overdue + due_7_days + due_30_days), 2
    )

    return render_template(
        "upcoming_payments.html",
        overdue=overdue,
        due_7_days=due_7_days,
        due_30_days=due_30_days,
        later=later,
        total_next_30=total_next_30,
        today=today,
    )


@payments_bp.route("/payments/mark-paid/<int:sub_id>", methods=["POST"])
@login_required
def mark_subscription_paid(sub_id: int):
    sub = Subscription.query.filter_by(id=sub_id, user_id=current_user.id).first_or_404()
    paid_date = _parse_date(request.form.get("payment_date", ""), date.today())
    due_date = sub.next_payment_date

    # Update pending payment if one exists for this due date, otherwise insert new
    pending = PaymentHistory.query.filter_by(
        user_id=current_user.id,
        subscription_id=sub.id,
        due_date=due_date,
        payment_status="Pending",
    ).first()

    if pending:
        pending.payment_status = "Paid"
        pending.payment_date = paid_date
        pending.notes = pending.notes or "Marked paid from upcoming renewals"
    else:
        payment = PaymentHistory(
            user_id=current_user.id,
            subscription_id=sub.id,
            amount=sub.amount,
            payment_date=paid_date,
            due_date=due_date,
            payment_method=sub.payment_method,
            payment_status="Paid",
            transaction_ref=f"PAY-{sub.id}-{paid_date.strftime('%Y%m%d')}",
            notes=f"Renewal payment for {sub.service_name}",
        )
        db.session.add(payment)

    # Advance renewal date
    sub.previous_payment_date = paid_date
    sub.next_payment_date = advance_next_payment_date(due_date, sub.billing_frequency)

    # Mark reminders for the settled due_date as read
    Reminder.query.filter_by(
        user_id=current_user.id,
        subscription_id=sub.id,
        due_date=due_date,
        is_read=False,
    ).update({"is_read": True})

    db.session.commit()
    generate_reminders(user_id=current_user.id)

    flash(
        f"Recorded payment for {sub.service_name}. Next renewal updated to {sub.next_payment_date.strftime('%d %b %Y')}.",
        "success",
    )
    return redirect(request.referrer or url_for("payments.upcoming_payments"))


@payments_bp.route("/payments/record", methods=["POST"])
@login_required
def record_manual_payment():
    sub_id = request.form.get("subscription_id", "").strip()
    sub = (
        Subscription.query.filter_by(id=int(sub_id), user_id=current_user.id).first()
        if sub_id.isdigit()
        else None
    )
    if not sub:
        flash("Selected subscription was not found.", "danger")
        return redirect(url_for("payments.payment_history"))

    try:
        amount = float(request.form.get("amount", sub.amount))
        if amount < 0:
            raise ValueError
    except ValueError:
        flash("Please enter a valid payment amount.", "danger")
        return redirect(url_for("payments.payment_history"))

    payment_date = _parse_date(request.form.get("payment_date", ""), date.today())
    payment_status = request.form.get("payment_status", "Paid").strip()
    if payment_status not in PaymentHistory.PAYMENT_STATUSES:
        payment_status = "Paid"

    payment_method = request.form.get("payment_method", sub.payment_method).strip()
    notes = request.form.get("notes", "").strip()

    payment = PaymentHistory(
        user_id=current_user.id,
        subscription_id=sub.id,
        amount=round(amount, 2),
        payment_date=payment_date,
        due_date=sub.next_payment_date,
        payment_method=payment_method or sub.payment_method,
        payment_status=payment_status,
        transaction_ref=f"MAN-{sub.id}-{datetime.now().strftime('%H%M%S')}",
        notes=notes or None,
    )
    db.session.add(payment)

    if payment_status == "Paid" and bool(request.form.get("advance_renewal")):
        sub.previous_payment_date = payment_date
        sub.next_payment_date = advance_next_payment_date(
            sub.next_payment_date, sub.billing_frequency
        )

    db.session.commit()
    flash(f"Payment record saved for {sub.service_name}.", "success")
    return redirect(url_for("payments.payment_history"))


@payments_bp.route("/payments/<int:payment_id>/status", methods=["POST"])
@login_required
def update_payment_status(payment_id: int):
    payment = PaymentHistory.query.filter_by(
        id=payment_id, user_id=current_user.id
    ).first_or_404()
    new_status = request.form.get("payment_status", "").strip()
    if new_status in PaymentHistory.PAYMENT_STATUSES:
        payment.payment_status = new_status
        db.session.commit()
        flash("Payment status updated.", "success")
    else:
        flash("Invalid payment status.", "danger")
    return redirect(url_for("payments.payment_history"))
