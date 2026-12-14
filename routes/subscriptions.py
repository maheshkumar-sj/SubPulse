from datetime import date, datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Category, PaymentHistory, Subscription
from services.billing import advance_next_payment_date, compute_subscription_metrics
from services.reminder_service import generate_reminders

subscriptions_bp = Blueprint("subscriptions", __name__, url_prefix="/subscriptions")


def _parse_date(val: str, default: date | None = None) -> date | None:
    if not val:
        return default
    try:
        return datetime.strptime(val.strip(), "%Y-%m-%d").date()
    except ValueError:
        return default


@subscriptions_bp.route("/")
@login_required
def list_subscriptions():
    search = request.args.get("search", "").strip()
    category_id = request.args.get("category_id", "").strip()
    status_filter = request.args.get("status", "").strip()
    frequency_filter = request.args.get("frequency", "").strip()

    query = Subscription.query.filter_by(user_id=current_user.id)
    if search:
        query = query.filter(Subscription.service_name.ilike(f"%{search}%"))
    if category_id.isdigit():
        query = query.filter(Subscription.category_id == int(category_id))
    if status_filter in Subscription.STATUSES:
        query = query.filter(Subscription.status == status_filter)
    if frequency_filter in Subscription.BILLING_FREQUENCIES:
        query = query.filter(Subscription.billing_frequency == frequency_filter)

    subscriptions = query.order_by(Subscription.next_payment_date.asc()).all()
    all_subs = Subscription.query.filter_by(user_id=current_user.id).all()
    metrics = compute_subscription_metrics(all_subs)
    categories = Category.query.order_by(Category.name.asc()).all()

    return render_template(
        "subscriptions.html",
        subscriptions=subscriptions,
        categories=categories,
        metrics=metrics,
        filters={
            "search": search,
            "category_id": category_id,
            "status": status_filter,
            "frequency": frequency_filter,
        },
        frequencies=Subscription.BILLING_FREQUENCIES,
        statuses=Subscription.STATUSES,
    )


@subscriptions_bp.route("/add", methods=["GET", "POST"])
@login_required
def add_subscription():
    categories = Category.query.order_by(Category.name.asc()).all()
    if request.method == "POST":
        service_name = request.form.get("service_name", "").strip()
        category_id = request.form.get("category_id", "").strip()
        amount_raw = request.form.get("amount", "").strip()
        billing_frequency = request.form.get("billing_frequency", "Monthly").strip()
        start_date = _parse_date(request.form.get("start_date", ""), date.today())
        next_payment_date = _parse_date(request.form.get("next_payment_date", ""))
        payment_method = request.form.get("payment_method", "UPI").strip()
        status = request.form.get("status", "Active").strip()
        usage_frequency = request.form.get("usage_frequency", "Weekly").strip()
        last_used_date = _parse_date(request.form.get("last_used_date", ""))
        service_logo = request.form.get("service_logo", "").strip()
        notes = request.form.get("notes", "").strip()
        record_initial_payment = bool(request.form.get("record_initial_payment"))

        if not service_name:
            flash("Service name is required.", "danger")
            return render_template(
                "add_subscription.html",
                categories=categories,
                form_data=request.form,
                today=date.today().isoformat(),
                frequencies=Subscription.BILLING_FREQUENCIES,
                statuses=Subscription.STATUSES,
                payment_methods=Subscription.PAYMENT_METHODS,
                usage_levels=Subscription.USAGE_LEVELS,
            )

        try:
            amount = float(amount_raw)
            if amount < 0:
                raise ValueError
        except ValueError:
            flash("Please enter a valid non-negative subscription amount.", "danger")
            return render_template(
                "add_subscription.html",
                categories=categories,
                form_data=request.form,
                today=date.today().isoformat(),
                frequencies=Subscription.BILLING_FREQUENCIES,
                statuses=Subscription.STATUSES,
                payment_methods=Subscription.PAYMENT_METHODS,
                usage_levels=Subscription.USAGE_LEVELS,
            )

        cat = db.session.get(Category, int(category_id)) if category_id.isdigit() else None
        if not cat:
            flash("Please select a valid category.", "danger")
            return render_template(
                "add_subscription.html",
                categories=categories,
                form_data=request.form,
                today=date.today().isoformat(),
                frequencies=Subscription.BILLING_FREQUENCIES,
                statuses=Subscription.STATUSES,
                payment_methods=Subscription.PAYMENT_METHODS,
                usage_levels=Subscription.USAGE_LEVELS,
            )

        if billing_frequency not in Subscription.BILLING_FREQUENCIES:
            billing_frequency = "Monthly"
        if status not in Subscription.STATUSES:
            status = "Active"
        if usage_frequency not in Subscription.USAGE_LEVELS:
            usage_frequency = "Weekly"
        if not next_payment_date:
            next_payment_date = advance_next_payment_date(start_date, billing_frequency)

        sub = Subscription(
            user_id=current_user.id,
            category_id=cat.id,
            service_name=service_name,
            amount=round(amount, 2),
            billing_frequency=billing_frequency,
            start_date=start_date,
            next_payment_date=next_payment_date,
            previous_payment_date=start_date if record_initial_payment else None,
            payment_method=payment_method or "UPI",
            status=status,
            usage_frequency=usage_frequency,
            last_used_date=last_used_date,
            service_logo=service_logo or None,
            notes=notes or None,
        )
        db.session.add(sub)
        db.session.flush()

        if record_initial_payment:
            payment = PaymentHistory(
                user_id=current_user.id,
                subscription_id=sub.id,
                amount=sub.amount,
                payment_date=start_date,
                due_date=start_date,
                payment_method=sub.payment_method,
                payment_status="Paid",
                transaction_ref=f"SUB-{sub.id}-INIT",
                notes="Initial subscription payment",
            )
            db.session.add(payment)

        db.session.commit()
        generate_reminders(user_id=current_user.id)
        flash(f"Added '{sub.service_name}' successfully!", "success")
        return redirect(url_for("subscriptions.list_subscriptions"))

    return render_template(
        "add_subscription.html",
        categories=categories,
        form_data={},
        today=date.today().isoformat(),
        frequencies=Subscription.BILLING_FREQUENCIES,
        statuses=Subscription.STATUSES,
        payment_methods=Subscription.PAYMENT_METHODS,
        usage_levels=Subscription.USAGE_LEVELS,
    )


@subscriptions_bp.route("/<int:sub_id>/edit", methods=["GET", "POST"])
@login_required
def edit_subscription(sub_id: int):
    sub = Subscription.query.filter_by(id=sub_id, user_id=current_user.id).first_or_404()
    categories = Category.query.order_by(Category.name.asc()).all()

    if request.method == "POST":
        service_name = request.form.get("service_name", "").strip()
        category_id = request.form.get("category_id", "").strip()
        amount_raw = request.form.get("amount", "").strip()
        billing_frequency = request.form.get("billing_frequency", sub.billing_frequency).strip()
        start_date = _parse_date(request.form.get("start_date", ""), sub.start_date)
        next_payment_date = _parse_date(
            request.form.get("next_payment_date", ""), sub.next_payment_date
        )
        payment_method = request.form.get("payment_method", sub.payment_method).strip()
        status = request.form.get("status", sub.status).strip()
        usage_frequency = request.form.get("usage_frequency", sub.usage_frequency).strip()
        last_used_date = _parse_date(request.form.get("last_used_date", ""))
        service_logo = request.form.get("service_logo", "").strip()
        notes = request.form.get("notes", "").strip()

        if not service_name:
            flash("Service name cannot be empty.", "danger")
            return redirect(url_for("subscriptions.edit_subscription", sub_id=sub.id))

        try:
            amount = float(amount_raw)
            if amount < 0:
                raise ValueError
        except ValueError:
            flash("Please enter a valid non-negative amount.", "danger")
            return redirect(url_for("subscriptions.edit_subscription", sub_id=sub.id))

        cat = db.session.get(Category, int(category_id)) if category_id.isdigit() else None
        if not cat:
            flash("Invalid category selected.", "danger")
            return redirect(url_for("subscriptions.edit_subscription", sub_id=sub.id))

        sub.service_name = service_name
        sub.category_id = cat.id
        sub.amount = round(amount, 2)
        if billing_frequency in Subscription.BILLING_FREQUENCIES:
            sub.billing_frequency = billing_frequency
        sub.start_date = start_date
        sub.next_payment_date = next_payment_date
        sub.payment_method = payment_method or "UPI"
        if status in Subscription.STATUSES:
            sub.status = status
        if usage_frequency in Subscription.USAGE_LEVELS:
            sub.usage_frequency = usage_frequency
        sub.last_used_date = last_used_date
        sub.service_logo = service_logo or None
        sub.notes = notes or None

        db.session.commit()
        generate_reminders(user_id=current_user.id)
        flash(f"Updated '{sub.service_name}'.", "success")
        return redirect(url_for("subscriptions.list_subscriptions"))

    return render_template(
        "edit_subscription.html",
        sub=sub,
        categories=categories,
        frequencies=Subscription.BILLING_FREQUENCIES,
        statuses=Subscription.STATUSES,
        payment_methods=Subscription.PAYMENT_METHODS,
        usage_levels=Subscription.USAGE_LEVELS,
    )


@subscriptions_bp.route("/<int:sub_id>/delete", methods=["POST"])
@login_required
def delete_subscription(sub_id: int):
    sub = Subscription.query.filter_by(id=sub_id, user_id=current_user.id).first_or_404()
    name = sub.service_name
    db.session.delete(sub)
    db.session.commit()
    flash(f"Deleted subscription '{name}'.", "info")
    return redirect(url_for("subscriptions.list_subscriptions"))


@subscriptions_bp.route("/<int:sub_id>/mark-used", methods=["POST"])
@login_required
def mark_used(sub_id: int):
    sub = Subscription.query.filter_by(id=sub_id, user_id=current_user.id).first_or_404()
    sub.last_used_date = date.today()
    if sub.usage_frequency in ("Unused", "Rarely"):
        sub.usage_frequency = "Weekly"
    db.session.commit()
    flash(f"Logged today's usage for '{sub.service_name}'.", "success")
    return redirect(request.referrer or url_for("subscriptions.list_subscriptions"))
