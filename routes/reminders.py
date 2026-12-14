from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Reminder
from services.reminder_service import generate_reminders

reminders_bp = Blueprint("reminders", __name__, url_prefix="/reminders")


@reminders_bp.route("/")
@login_required
def list_reminders():
    generate_reminders(user_id=current_user.id)

    filter_type = request.args.get("type", "").strip()
    show_only = request.args.get("state", "all").strip()

    query = Reminder.query.filter_by(user_id=current_user.id)
    if filter_type in Reminder.REMINDER_TYPES:
        query = query.filter_by(reminder_type=filter_type)
    if show_only == "unread":
        query = query.filter_by(is_read=False)

    reminders = query.order_by(Reminder.is_read.asc(), Reminder.due_date.asc()).all()
    unread_count = Reminder.query.filter_by(
        user_id=current_user.id, is_read=False
    ).count()

    return render_template(
        "reminders.html",
        reminders=reminders,
        unread_count=unread_count,
        filter_type=filter_type,
        show_only=show_only,
    )


@reminders_bp.route("/refresh", methods=["POST"])
@login_required
def refresh_reminders():
    created = generate_reminders(user_id=current_user.id)
    if created > 0:
        flash(f"Generated {created} new payment reminder(s).", "info")
    else:
        flash("All reminders are up to date.", "success")
    return redirect(url_for("reminders.list_reminders"))


@reminders_bp.route("/<int:reminder_id>/read", methods=["POST"])
@login_required
def mark_read(reminder_id: int):
    reminder = Reminder.query.filter_by(
        id=reminder_id, user_id=current_user.id
    ).first_or_404()
    reminder.is_read = True
    db.session.commit()
    flash("Reminder marked as read.", "success")
    return redirect(request.referrer or url_for("reminders.list_reminders"))


@reminders_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    Reminder.query.filter_by(user_id=current_user.id, is_read=False).update(
        {"is_read": True}
    )
    db.session.commit()
    flash("All reminders marked as read.", "success")
    return redirect(url_for("reminders.list_reminders"))


@reminders_bp.route("/api/unread-count")
@login_required
def unread_count_api():
    count = Reminder.query.filter_by(user_id=current_user.id, is_read=False).count()
    return jsonify({"unread_count": count})
