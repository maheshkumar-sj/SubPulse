from datetime import datetime, timezone
from functools import wraps
from urllib.parse import urlparse

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from extensions import db
from models import User, UserSetting
from services.reminder_service import generate_reminders

auth_bp = Blueprint("auth", __name__)


def admin_required(func):
    """Ensure authenticated user has administrator role."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.url))
        if not current_user.is_admin:
            abort(403)
        return func(*args, **kwargs)

    return wrapper


def _is_safe_next_url(target: str) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.user_dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        monthly_budget_raw = request.form.get("monthly_budget", "5000").strip()

        if len(full_name) < 2:
            flash("Please enter your full name (at least 2 characters).", "danger")
            return render_template("register.html", form_data=request.form)

        if "@" not in email or "." not in email.split("@")[-1]:
            flash("Please provide a valid email address.", "danger")
            return render_template("register.html", form_data=request.form)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form_data=request.form)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", form_data=request.form)

        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists. Please sign in.", "warning")
            return redirect(url_for("auth.login"))

        try:
            monthly_budget = max(0.0, float(monthly_budget_raw or 5000.0))
        except ValueError:
            monthly_budget = 5000.0

        user = User(full_name=full_name, email=email, role="user")
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        settings = UserSetting(user_id=user.id, monthly_budget=monthly_budget)
        db.session.add(settings)
        db.session.commit()

        flash("Account created successfully! Welcome to SubPulse.", "success")
        login_user(user)
        return redirect(url_for("dashboard.user_dashboard"))

    return render_template("register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("admin.admin_dashboard"))
        return redirect(url_for("dashboard.user_dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", email=email)

        if not user.is_active_account:
            flash("Your account has been deactivated. Contact administrator.", "danger")
            return render_template("login.html", email=email)

        user.last_login_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.session.commit()

        login_user(user, remember=remember)
        generate_reminders(user_id=user.id)

        next_url = request.args.get("next", "")
        if _is_safe_next_url(next_url):
            return redirect(next_url)
        if user.is_admin:
            return redirect(url_for("admin.admin_dashboard"))
        return redirect(url_for("dashboard.user_dashboard"))

    return render_template("login.html", email="")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Local self-service password reset interface (no external email gateway required)."""
    reset_success = False
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        full_name = request.form.get("full_name", "").strip()
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        user = User.query.filter_by(email=email).first()
        if not user or user.full_name.strip().lower() != full_name.lower():
            flash(
                "Verification failed: email and registered full name did not match our records.",
                "danger",
            )
            return render_template("forgot_password.html", reset_success=False)

        if len(new_password) < 6:
            flash("New password must be at least 6 characters long.", "danger")
            return render_template("forgot_password.html", reset_success=False)

        if new_password != confirm_password:
            flash("New passwords do not match.", "danger")
            return render_template("forgot_password.html", reset_success=False)

        user.set_password(new_password)
        db.session.commit()
        reset_success = True
        flash("Password updated successfully! You can now sign in.", "success")

    return render_template("forgot_password.html", reset_success=reset_success)


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if not current_user.settings:
        settings = UserSetting(user_id=current_user.id)
        db.session.add(settings)
        db.session.commit()

    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            phone = request.form.get("phone", "").strip()
            bio = request.form.get("bio", "").strip()
            if len(full_name) < 2:
                flash("Full name must be at least 2 characters.", "danger")
            else:
                current_user.full_name = full_name
                current_user.phone = phone or None
                current_user.bio = bio or None
                db.session.commit()
                flash("Profile details updated.", "success")

        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")
            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                current_user.set_password(new_pw)
                db.session.commit()
                flash("Password changed successfully.", "success")

        elif action == "update_preferences":
            s = current_user.settings
            currency = request.form.get("currency_symbol", "₹").strip()
            if currency not in ("₹", "$", "€", "£"):
                currency = "₹"
            try:
                budget = max(0.0, float(request.form.get("monthly_budget", 5000)))
            except ValueError:
                budget = 5000.0

            theme = request.form.get("theme", "light")
            if theme not in ("light", "dark"):
                theme = "light"

            s.currency_symbol = currency
            s.monthly_budget = budget
            s.theme = theme
            s.email_reminders_enabled = bool(request.form.get("email_reminders_enabled"))
            s.remind_7_days = bool(request.form.get("remind_7_days"))
            s.remind_3_days = bool(request.form.get("remind_3_days"))
            s.remind_1_day = bool(request.form.get("remind_1_day"))
            s.remind_due_today = bool(request.form.get("remind_due_today"))
            s.remind_overdue = bool(request.form.get("remind_overdue"))
            db.session.commit()
            flash("Notification and display preferences saved.", "success")

        return redirect(url_for("auth.profile"))

    return render_template("profile.html")


@auth_bp.route("/api/theme", methods=["POST"])
@login_required
def toggle_theme():
    data = request.get_json(silent=True) or {}
    theme = data.get("theme", "light")
    if theme not in ("light", "dark"):
        return jsonify({"error": "Invalid theme"}), 400
    if not current_user.settings:
        db.session.add(UserSetting(user_id=current_user.id, theme=theme))
    else:
        current_user.settings.theme = theme
    db.session.commit()
    return jsonify({"status": "ok", "theme": theme})
