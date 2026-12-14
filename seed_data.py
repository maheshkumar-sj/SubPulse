"""Seed realistic sample users, 16+ subscriptions, payment history, and reminders."""

from datetime import date, datetime, timedelta, timezone
from dateutil.relativedelta import relativedelta

from app import create_app
from extensions import db
from init_db import initialize_database
from models import Category, PaymentHistory, Reminder, Subscription, User, UserSetting
from services.reminder_service import generate_reminders


def seed_sample_data(app=None) -> None:
    target_app = app or create_app()
    initialize_database(target_app)

    with target_app.app_context():
        # 1. Create or fetch Admin & Demo User
        admin = User.query.filter_by(email="admin@subpulse.local").first()
        if not admin:
            admin = User(
                full_name="System Administrator",
                email="admin@subpulse.local",
                role="admin",
                phone="+91 98000 00001",
                bio="Platform administrator managing SubPulse categories and settings.",
                last_login_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            admin.set_password("Admin@123")
            db.session.add(admin)
            db.session.flush()
            db.session.add(
                UserSetting(user_id=admin.id, monthly_budget=10000.0, theme="light")
            )

        demo_user = User.query.filter_by(email="user@subpulse.local").first()
        if not demo_user:
            demo_user = User(
                full_name="Aarav Sharma",
                email="user@subpulse.local",
                role="user",
                phone="+91 98765 43210",
                bio="MCA student & full-stack developer tracking personal subscriptions.",
                last_login_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
            demo_user.set_password("User@123")
            db.session.add(demo_user)
            db.session.flush()
            db.session.add(
                UserSetting(
                    user_id=demo_user.id,
                    monthly_budget=6000.0,
                    currency_symbol="₹",
                    theme="light",
                )
            )

        # Second sample user to verify multi-user isolation & admin stats
        second_user = User.query.filter_by(email="priya@subpulse.local").first()
        if not second_user:
            second_user = User(
                full_name="Priya Nair",
                email="priya@subpulse.local",
                role="user",
                phone="+91 91234 56789",
                bio="UI/UX designer tracking creative & fitness plans.",
                last_login_at=datetime.now(timezone.utc).replace(tzinfo=None)
                - timedelta(days=2),
            )
            second_user.set_password("Priya@123")
            db.session.add(second_user)
            db.session.flush()
            db.session.add(
                UserSetting(user_id=second_user.id, monthly_budget=4500.0, theme="light")
            )

        db.session.commit()

        # Skip seeding subscriptions if demo_user already has subscriptions
        if Subscription.query.filter_by(user_id=demo_user.id).count() >= 15:
            print("Sample subscriptions already seeded.")
            return

        cats = {c.name: c.id for c in Category.query.all()}
        today = date.today()

        sample_subscriptions = [
            # (service, category, amount, freq, next_offset_days, method, status, usage, last_used_offset, logo, notes)
            (
                "Netflix",
                "Entertainment",
                649.0,
                "Monthly",
                0,  # Due today!
                "Credit Card",
                "Active",
                "Daily",
                -1,
                "bi-film",
                "4K Ultra HD family plan",
            ),
            (
                "Spotify",
                "Music",
                119.0,
                "Monthly",
                2,  # 3-day reminder!
                "UPI",
                "Active",
                "Daily",
                0,
                "bi-spotify",
                "Individual ad-free music plan",
            ),
            (
                "YouTube Premium",
                "Entertainment",
                149.0,
                "Monthly",
                1,  # 1-day reminder!
                "UPI",
                "Active",
                "Daily",
                0,
                "bi-youtube",
                "Ad-free YouTube + YouTube Music",
            ),
            (
                "Amazon Prime",
                "Shopping",
                1499.0,
                "Yearly",
                6,  # 7-day reminder!
                "Credit Card",
                "Active",
                "Weekly",
                -4,
                "bi-box-seam",
                "Annual Prime shopping & Prime Video",
            ),
            (
                "Microsoft 365",
                "Software",
                489.0,
                "Monthly",
                -2,  # Overdue!
                "Auto-Debit",
                "Active",
                "Weekly",
                -3,
                "bi-microsoft",
                "Office apps + 1TB OneDrive",
            ),
            (
                "Google One",
                "Cloud Storage",
                130.0,
                "Monthly",
                12,
                "UPI",
                "Active",
                "Daily",
                -1,
                "bi-cloud-check",
                "100 GB Google Drive & Photos storage",
            ),
            (
                "Cult.fit Gym Membership",
                "Fitness",
                3600.0,
                "Quarterly",
                18,
                "Debit Card",
                "Active",
                "Rarely",
                -52,
                "bi-heart-pulse",
                "All-access city gym pass — check attendance",
            ),
            (
                "Coursera Plus",
                "Education",
                4999.0,
                "Half-yearly",
                25,
                "Credit Card",
                "Active",
                "Weekly",
                -5,
                "bi-mortarboard",
                "MCA & cloud certification tracks",
            ),
            (
                "Udemy Pro",
                "Education",
                899.0,
                "Monthly",
                10,
                "UPI",
                "Active",
                "Unused",
                -65,
                "bi-journal-code",
                "Duplicate learning plan — evaluate cancelling",
            ),
            (
                "Apple iCloud+",
                "Cloud Storage",
                75.0,
                "Monthly",
                15,
                "Wallet",
                "Active",
                "Daily",
                -1,
                "bi-cloud",
                "50 GB mobile backup",
            ),
            (
                "Notion Plus",
                "Software",
                690.0,
                "Monthly",
                20,
                "Credit Card",
                "Active",
                "Daily",
                0,
                "bi-journal-richtext",
                "Project docs & MCA notes workspace",
            ),
            (
                "JioSaavn Pro",
                "Music",
                99.0,
                "Monthly",
                5,
                "UPI",
                "Active",
                "Unused",
                -60,
                "bi-music-note",
                "Duplicate music service alongside Spotify",
            ),
            (
                "Zomato Gold",
                "Shopping",
                199.0,
                "Quarterly",
                28,
                "UPI",
                "Active",
                "Weekly",
                -6,
                "bi-bag-heart",
                "Free delivery & dining discount",
            ),
            (
                "Daily News Digest",
                "Other",
                12.0,
                "Daily",
                1,
                "Wallet",
                "Active",
                "Daily",
                0,
                "bi-newspaper",
                "Micro daily tech digest",
            ),
            (
                "Weekly Meal Planner",
                "Fitness",
                149.0,
                "Weekly",
                4,
                "UPI",
                "Active",
                "Weekly",
                -2,
                "bi-calendar-check",
                "Macro & meal prep guide",
            ),
            (
                "Disney+ Hotstar",
                "Entertainment",
                899.0,
                "Yearly",
                -30,
                "UPI",
                "Expired",
                "Unused",
                -90,
                "bi-tv",
                "Previous cricket season subscription",
            ),
            (
                "Adobe Creative Cloud",
                "Software",
                1675.0,
                "Monthly",
                -15,
                "Credit Card",
                "Cancelled",
                "Unused",
                -110,
                "bi-palette",
                "Cancelled after semester project",
            ),
        ]

        created_subs = []
        for idx, item in enumerate(sample_subscriptions):
            (
                name,
                cat_name,
                amount,
                freq,
                offset_days,
                method,
                status,
                usage,
                last_used_off,
                logo,
                notes,
            ) = item
            next_due = today + timedelta(days=offset_days)
            start_d = today - relativedelta(months=5, days=(idx % 10) + 1)
            prev_pay = next_due - relativedelta(months=1) if freq == "Monthly" else start_d
            last_used = today + timedelta(days=last_used_off)

            sub = Subscription(
                user_id=demo_user.id,
                category_id=cats.get(cat_name, cats["Other"]),
                service_name=name,
                amount=amount,
                billing_frequency=freq,
                start_date=start_d,
                next_payment_date=next_due,
                previous_payment_date=prev_pay,
                payment_method=method,
                status=status,
                usage_frequency=usage,
                last_used_date=last_used,
                service_logo=logo,
                notes=notes,
            )
            db.session.add(sub)
            created_subs.append(sub)

        db.session.flush()

        # Generate 4 months of realistic payment history for monthly/active subs
        for s_idx, sub in enumerate(created_subs):
            if sub.billing_frequency == "Monthly":
                for m_back in range(1, 5):
                    p_date = today.replace(day=min(28, sub.next_payment_date.day)) - relativedelta(months=m_back)
                    p_status = "Paid"
                    if m_back == 1 and sub.service_name == "Microsoft 365":
                        p_status = "Overdue"
                    db.session.add(
                        PaymentHistory(
                            user_id=demo_user.id,
                            subscription_id=sub.id,
                            amount=sub.amount,
                            payment_date=p_date,
                            due_date=p_date,
                            payment_method=sub.payment_method,
                            payment_status=p_status,
                            transaction_ref=f"TXN-{sub.id}-{p_date.strftime('%Y%m')}",
                            notes=f"Auto-billed {sub.billing_frequency.lower()} cycle",
                        )
                    )
            else:
                db.session.add(
                    PaymentHistory(
                        user_id=demo_user.id,
                        subscription_id=sub.id,
                        amount=sub.amount,
                        payment_date=sub.start_date,
                        due_date=sub.start_date,
                        payment_method=sub.payment_method,
                        payment_status="Paid",
                        transaction_ref=f"TXN-{sub.id}-INIT",
                        notes=f"Initial {sub.billing_frequency.lower()} payment",
                    )
                )

        # Add a pending payment for Netflix due today
        netflix = next((s for s in created_subs if s.service_name == "Netflix"), None)
        if netflix:
            db.session.add(
                PaymentHistory(
                    user_id=demo_user.id,
                    subscription_id=netflix.id,
                    amount=netflix.amount,
                    payment_date=today,
                    due_date=netflix.next_payment_date,
                    payment_method=netflix.payment_method,
                    payment_status="Pending",
                    transaction_ref=f"PEND-{netflix.id}-{today.strftime('%Y%m')}",
                    notes="Awaiting renewal confirmation",
                )
            )

        # Seed a few subscriptions for second_user too
        priya_subs = [
            ("Figma Professional", "Software", 1200.0, "Monthly", 4, "Credit Card", "Active", "Daily"),
            ("Spotify", "Music", 119.0, "Monthly", 9, "UPI", "Active", "Daily"),
            ("Canva Pro", "Software", 499.0, "Monthly", 14, "UPI", "Active", "Weekly"),
        ]
        for pname, pcat, pamt, pfreq, poff, pmethod, pstat, pusage in priya_subs:
            psub = Subscription(
                user_id=second_user.id,
                category_id=cats.get(pcat, cats["Other"]),
                service_name=pname,
                amount=pamt,
                billing_frequency=pfreq,
                start_date=today - relativedelta(months=2),
                next_payment_date=today + timedelta(days=poff),
                previous_payment_date=today - relativedelta(months=1),
                payment_method=pmethod,
                status=pstat,
                usage_frequency=pusage,
                last_used_date=today - timedelta(days=1),
            )
            db.session.add(psub)

        db.session.commit()
        generate_reminders()
        print("Sample data seeded successfully (17 demo user subscriptions + 3 secondary user subscriptions).")


if __name__ == "__main__":
    seed_sample_data()
