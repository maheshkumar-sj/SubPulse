import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from config import TestingConfig
from extensions import db
from init_db import initialize_database
from models import Category, PaymentHistory, Reminder, Subscription, User, UserSetting
from services.billing import (
    advance_next_payment_date,
    calculate_monthly_equivalent,
    calculate_yearly_equivalent,
    compute_subscription_metrics,
)
from services.insights import build_subscription_insights
from services.reminder_service import generate_reminders


class SubPulseTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestingConfig)
        self.client = self.app.test_client()
        initialize_database(self.app)

        with self.app.app_context():
            cat_ent = Category.query.filter_by(name="Entertainment").first()
            cat_music = Category.query.filter_by(name="Music").first()
            self.cat_ent_id = cat_ent.id
            self.cat_music_id = cat_music.id

            u1 = User(full_name="Alice Tester", email="alice@test.local", role="user")
            u1.set_password("Secret123")
            u2 = User(full_name="Bob Tester", email="bob@test.local", role="user")
            u2.set_password("Secret123")
            admin = User(full_name="Admin Tester", email="admin@test.local", role="admin")
            admin.set_password("Admin123")

            db.session.add_all([u1, u2, admin])
            db.session.flush()
            db.session.add_all([
                UserSetting(user_id=u1.id, monthly_budget=3000.0),
                UserSetting(user_id=u2.id, monthly_budget=3000.0),
                UserSetting(user_id=admin.id, monthly_budget=5000.0),
            ])
            db.session.commit()

            self.u1_id = u1.id
            self.u2_id = u2.id
            self.admin_id = admin.id

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()

    def login(self, email, password):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def test_01_registration_and_login_flow(self):
        res = self.client.post(
            "/register",
            data={
                "full_name": "Charlie User",
                "email": "charlie@test.local",
                "monthly_budget": "4000",
                "password": "Password1",
                "confirm_password": "Password1",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Charlie", res.data)

        self.client.get("/logout", follow_redirects=True)
        bad_res = self.login("charlie@test.local", "WrongPass")
        self.assertIn(b"Invalid email or password", bad_res.data)

        ok_res = self.login("charlie@test.local", "Password1")
        self.assertEqual(ok_res.status_code, 200)
        self.assertIn(b"Monthly Expense", ok_res.data)

    def test_02_expense_calculations_prompt_example(self):
        # Verify exact prompt example: Netflix 199 + Spotify 119 + YouTube Premium 149 = 467/mo, 5604/yr
        self.assertEqual(calculate_monthly_equivalent(199, "Monthly"), 199.0)
        self.assertEqual(calculate_yearly_equivalent(199, "Monthly"), 2388.0)

        with self.app.app_context():
            today = date.today()
            s1 = Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="Netflix", amount=199, billing_frequency="Monthly", status="Active", start_date=today, next_payment_date=today + timedelta(days=5))
            s2 = Subscription(user_id=self.u1_id, category_id=self.cat_music_id, service_name="Spotify", amount=119, billing_frequency="Monthly", status="Active", start_date=today, next_payment_date=today + timedelta(days=5))
            s3 = Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="YouTube Premium", amount=149, billing_frequency="Monthly", status="Active", start_date=today, next_payment_date=today + timedelta(days=5))
            metrics = compute_subscription_metrics([s1, s2, s3])
            self.assertEqual(metrics["total_monthly"], 467.0)
            self.assertEqual(metrics["total_yearly"], 5604.0)

        # Verify other billing frequencies
        self.assertEqual(calculate_yearly_equivalent(10, "Daily"), 3650.0)
        self.assertEqual(calculate_yearly_equivalent(100, "Weekly"), 5200.0)
        self.assertEqual(calculate_monthly_equivalent(300, "Quarterly"), 100.0)
        self.assertEqual(calculate_monthly_equivalent(600, "Half-yearly"), 100.0)
        self.assertEqual(calculate_monthly_equivalent(1200, "Yearly"), 100.0)

    def test_03_subscription_crud_and_recurring_payment(self):
        self.login("alice@test.local", "Secret123")
        today = date.today()
        res = self.client.post(
            "/subscriptions/add",
            data={
                "service_name": "CloudBackup Pro",
                "category_id": str(self.cat_ent_id),
                "amount": "299",
                "billing_frequency": "Monthly",
                "start_date": today.isoformat(),
                "next_payment_date": today.isoformat(),
                "payment_method": "UPI",
                "status": "Active",
                "usage_frequency": "Daily",
                "record_initial_payment": "on",
            },
            follow_redirects=True,
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"CloudBackup Pro", res.data)

        with self.app.app_context():
            sub = Subscription.query.filter_by(user_id=self.u1_id, service_name="CloudBackup Pro").first()
            self.assertIsNotNone(sub)
            sub_id = sub.id
            orig_due = sub.next_payment_date

        # Edit subscription
        edit_res = self.client.post(
            f"/subscriptions/{sub_id}/edit",
            data={
                "service_name": "CloudBackup Ultra",
                "category_id": str(self.cat_ent_id),
                "amount": "399",
                "billing_frequency": "Monthly",
                "start_date": today.isoformat(),
                "next_payment_date": orig_due.isoformat(),
                "payment_method": "Credit Card",
                "status": "Active",
                "usage_frequency": "Unused",
            },
            follow_redirects=True,
        )
        self.assertIn(b"CloudBackup Ultra", edit_res.data)

        # Mark paid & check renewal advancement
        pay_res = self.client.post(
            f"/payments/mark-paid/{sub_id}",
            data={"payment_date": today.isoformat()},
            follow_redirects=True,
        )
        self.assertEqual(pay_res.status_code, 200)
        with self.app.app_context():
            sub = db.session.get(Subscription, sub_id)
            expected_next = advance_next_payment_date(orig_due, "Monthly")
            self.assertEqual(sub.next_payment_date, expected_next)
            self.assertGreaterEqual(sub.payments.count(), 2)

        # Delete subscription
        del_res = self.client.post(f"/subscriptions/{sub_id}/delete", follow_redirects=True)
        self.assertEqual(del_res.status_code, 200)
        with self.app.app_context():
            self.assertIsNone(db.session.get(Subscription, sub_id))

    def test_04_reminders_and_insights(self):
        with self.app.app_context():
            today = date.today()
            subs = [
                Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="SubOverdue", amount=100, billing_frequency="Monthly", start_date=today - timedelta(days=35), next_payment_date=today - timedelta(days=2), usage_frequency="Unused"),
                Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="SubToday", amount=200, billing_frequency="Monthly", start_date=today - timedelta(days=30), next_payment_date=today, usage_frequency="Daily"),
                Subscription(user_id=self.u1_id, category_id=self.cat_music_id, service_name="Sub1Day", amount=150, billing_frequency="Monthly", start_date=today - timedelta(days=29), next_payment_date=today + timedelta(days=1), usage_frequency="Weekly"),
                Subscription(user_id=self.u1_id, category_id=self.cat_music_id, service_name="Sub3Day", amount=150, billing_frequency="Monthly", start_date=today - timedelta(days=27), next_payment_date=today + timedelta(days=3), usage_frequency="Rarely"),
                Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="Sub7Day", amount=300, billing_frequency="Monthly", start_date=today - timedelta(days=23), next_payment_date=today + timedelta(days=6), usage_frequency="Daily"),
            ]
            db.session.add_all(subs)
            db.session.commit()

            created = generate_reminders(user_id=self.u1_id)
            self.assertEqual(created, 5)
            # Second run should not duplicate reminders
            created_again = generate_reminders(user_id=self.u1_id)
            self.assertEqual(created_again, 0)

            reminders = Reminder.query.filter_by(user_id=self.u1_id).all()
            types = {r.reminder_type for r in reminders}
            self.assertEqual(types, {"overdue", "due_today", "1_day", "3_day", "7_day"})

            insights = build_subscription_insights(self.u1_id, subs, [], monthly_budget=3000.0)
            self.assertEqual(len(insights["unused_subs"]), 2)
            self.assertEqual(len(insights["duplicate_groups"]), 2)

    def test_05_analytics_csv_and_pdf_exports(self):
        with self.app.app_context():
            today = date.today()
            s = Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="StreamMax", amount=499, billing_frequency="Monthly", start_date=today, next_payment_date=today + timedelta(days=10))
            db.session.add(s)
            db.session.flush()
            db.session.add(PaymentHistory(user_id=self.u1_id, subscription_id=s.id, amount=499, payment_date=today, payment_method="UPI", payment_status="Paid"))
            db.session.commit()

        self.login("alice@test.local", "Secret123")

        api_res = self.client.get("/api/analytics/data")
        self.assertEqual(api_res.status_code, 200)
        payload = api_res.get_json()
        self.assertIn("monthly", payload)
        self.assertIn("category", payload)
        self.assertIn("StreamMax", payload["comparison"]["labels"])

        csv_sub = self.client.get("/reports/export/csv?scope=subscriptions")
        self.assertEqual(csv_sub.status_code, 200)
        self.assertIn(b"StreamMax", csv_sub.data)

        csv_pay = self.client.get("/reports/export/csv?scope=payments")
        self.assertEqual(csv_pay.status_code, 200)
        self.assertIn(b"499.0", csv_pay.data)

        pdf_res = self.client.get("/reports/export/pdf?report_type=monthly")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res.mimetype, "application/pdf")
        self.assertTrue(pdf_res.data.startswith(b"%PDF-"))

    def test_06_access_control_and_admin_authorization(self):
        with self.app.app_context():
            today = date.today()
            bob_sub = Subscription(user_id=self.u2_id, category_id=self.cat_ent_id, service_name="BobPrivatePlan", amount=999, billing_frequency="Monthly", start_date=today, next_payment_date=today + timedelta(days=4))
            db.session.add(bob_sub)
            db.session.commit()
            bob_sub_id = bob_sub.id

        # Alice cannot access Bob's subscription or Admin Console
        self.login("alice@test.local", "Secret123")
        self.assertEqual(self.client.get(f"/subscriptions/{bob_sub_id}/edit").status_code, 404)
        self.assertEqual(self.client.post(f"/subscriptions/{bob_sub_id}/delete").status_code, 404)
        self.assertEqual(self.client.post(f"/payments/mark-paid/{bob_sub_id}").status_code, 404)
        self.assertEqual(self.client.get("/admin/").status_code, 403)

        # Admin can access Admin Console
        self.client.get("/logout")
        self.login("admin@test.local", "Admin123")
        admin_res = self.client.get("/admin/")
        self.assertEqual(admin_res.status_code, 200)
        self.assertIn(b"Administrator Console", admin_res.data)
        self.assertNotIn(b"BobPrivatePlan", admin_res.data)

    def test_07_all_pages_render_without_errors(self):
        # Public pages
        for route in ["/", "/login", "/register", "/forgot-password"]:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Failed route: {route}")

        # Seed a subscription for Alice and render all authenticated pages
        with self.app.app_context():
            today = date.today()
            s = Subscription(user_id=self.u1_id, category_id=self.cat_ent_id, service_name="DemoRender", amount=249, billing_frequency="Monthly", start_date=today, next_payment_date=today + timedelta(days=2))
            db.session.add(s)
            db.session.commit()
            sid = s.id

        self.login("alice@test.local", "Secret123")
        auth_routes = [
            "/dashboard",
            "/subscriptions/",
            "/subscriptions/add",
            f"/subscriptions/{sid}/edit",
            "/payments",
            "/upcoming-payments",
            "/reminders/",
            "/analytics",
            "/reports",
            "/profile",
        ]
        for route in auth_routes:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Failed auth route: {route}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
