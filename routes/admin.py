from datetime import datetime, timedelta, timezone
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from extensions import db
from models import AppSetting, Category, Reminder, Subscription, User
from routes.auth import admin_required
from services.billing import calculate_monthly_equivalent

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/")
@login_required
@admin_required
def admin_dashboard():
    total_users = User.query.count()
    active_users = User.query.filter_by(is_active_account=True).count()
    seven_days_ago = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=7)
    recently_active_users = User.query.filter(
        User.last_login_at >= seven_days_ago
    ).count()

    total_subscriptions = Subscription.query.count()
    active_subscriptions = Subscription.query.filter_by(status="Active").count()
    total_reminders = Reminder.query.count()

    # Aggregate platform volume (no private per-user payment details exposed)
    all_active_subs = Subscription.query.filter_by(status="Active").all()
    platform_monthly_volume = round(
        sum(
            calculate_monthly_equivalent(s.amount, s.billing_frequency)
            for s in all_active_subs
        ),
        2,
    )

    # Category summary with subscription counts
    categories = Category.query.order_by(Category.name.asc()).all()
    category_stats = []
    for cat in categories:
        count = Subscription.query.filter_by(category_id=cat.id).count()
        active_cat_count = Subscription.query.filter_by(
            category_id=cat.id, status="Active"
        ).count()
        category_stats.append(
            {
                "category": cat,
                "total_count": count,
                "active_count": active_cat_count,
            }
        )

    # User list with aggregate subscription count only (privacy preserving)
    users = User.query.order_by(User.created_at.desc()).all()
    sub_counts_rows = (
        db.session.query(Subscription.user_id, func.count(Subscription.id))
        .group_by(Subscription.user_id)
        .all()
    )
    user_sub_counts = dict(sub_counts_rows)

    app_settings = AppSetting.query.order_by(AppSetting.key.asc()).all()

    return render_template(
        "admin_dashboard.html",
        stats={
            "total_users": total_users,
            "active_users": active_users,
            "recently_active_users": recently_active_users,
            "total_subscriptions": total_subscriptions,
            "active_subscriptions": active_subscriptions,
            "total_reminders": total_reminders,
            "platform_monthly_volume": platform_monthly_volume,
        },
        category_stats=category_stats,
        users=users,
        user_sub_counts=user_sub_counts,
        app_settings=app_settings,
    )


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@login_required
@admin_required
def toggle_user_status(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    if user.id == current_user.id:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect(url_for("admin.admin_dashboard"))

    user.is_active_account = not user.is_active_account
    db.session.commit()
    state = "activated" if user.is_active_account else "deactivated"
    flash(f"User {user.email} has been {state}.", "success")
    return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route("/categories/add", methods=["POST"])
@login_required
@admin_required
def add_category():
    name = request.form.get("name", "").strip()
    icon = request.form.get("icon", "bi-tag").strip() or "bi-tag"
    color = request.form.get("color", "#6366f1").strip() or "#6366f1"
    description = request.form.get("description", "").strip()

    if len(name) < 2:
        flash("Category name must be at least 2 characters.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    slug = name.lower().replace(" ", "-")
    if Category.query.filter(
        (Category.name == name) | (Category.slug == slug)
    ).first():
        flash("A category with that name already exists.", "warning")
        return redirect(url_for("admin.admin_dashboard"))

    cat = Category(
        name=name,
        slug=slug,
        icon=icon,
        color=color,
        description=description or None,
        is_system=False,
    )
    db.session.add(cat)
    db.session.commit()
    flash(f"Category '{name}' created.", "success")
    return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route("/categories/<int:cat_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_category(cat_id: int):
    cat = db.session.get(Category, cat_id)
    if not cat:
        flash("Category not found.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    if cat.is_system:
        flash("System default categories cannot be deleted.", "warning")
        return redirect(url_for("admin.admin_dashboard"))

    if cat.subscriptions.count() > 0:
        flash("Cannot delete a category that still has subscriptions assigned.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    db.session.delete(cat)
    db.session.commit()
    flash(f"Deleted category '{cat.name}'.", "info")
    return redirect(url_for("admin.admin_dashboard"))


@admin_bp.route("/settings/update", methods=["POST"])
@login_required
@admin_required
def update_app_settings():
    for key in request.form:
        if key.startswith("setting_"):
            setting_key = key.replace("setting_", "", 1)
            setting = AppSetting.query.filter_by(key=setting_key).first()
            if setting:
                setting.value = request.form.get(key, "").strip()
    db.session.commit()
    flash("Application settings updated.", "success")
    return redirect(url_for("admin.admin_dashboard"))
