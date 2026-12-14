# SubPulse — Subscription and Recurring Payment Tracker

**MCA Advanced Mini Project**  
A commercial-grade SaaS web application built with **Python 3.11+**, **Flask**, **SQLite / SQLAlchemy ORM**, **Bootstrap 5**, **Chart.js**, **Pandas**, **APScheduler**, and **ReportLab** to help users monitor subscriptions, recurring payments, renewal alerts, and spending habits from one unified dashboard.

---

## 1. Key Features

- **User Authentication & Security**: Registration, Login/Logout, Forgot Password self-service reset, Profile & Password updates, Werkzeug PBKDF2 password hashing, Flask-WTF CSRF protection, and strict per-user record isolation.
- **Executive Dashboard**: 8 real-time KPI cards (Active Subscriptions, Monthly Expense, Yearly Expense, Upcoming Payments, Average Monthly Cost, Most Expensive Service, Expired Plans, Cancelled Plans), monthly budget progress bar, unread reminder alerts, upcoming renewals, and recent transactions.
- **Subscription Management (CRUD)**: Add, edit, delete, search, and filter subscriptions across 8 categories (`Entertainment`, `Education`, `Software`, `Shopping`, `Music`, `Cloud Storage`, `Fitness`, `Other`) and 6 billing frequencies (`Daily`, `Weekly`, `Monthly`, `Quarterly`, `Half-yearly`, `Yearly`).
- **Recurring Expense Engine**: Normalizes every billing cycle into monthly and yearly equivalents (`Daily ×365`, `Weekly ×52`, `Monthly ×12`, `Quarterly ×4`, `Half-yearly ×2`, `Yearly ×1`) and automatically advances `next_payment_date` using `dateutil.relativedelta` when marked Paid.
- **Automated Reminder System (APScheduler)**: Periodic background checks generating non-duplicate `7_day`, `3_day`, `1_day`, `due_today`, and `overdue` notifications in-app, plus optional SMTP email delivery when configured in `.env`.
- **Interactive Analytics & Insights (Chart.js)**:
  1. Monthly Expense Chart (Actual Paid vs Monthly Commitment)
  2. Yearly Cumulative Spending Projection
  3. Category-wise Expense Doughnut Chart
  4. Subscription Cost Comparison Bar Chart
  5. Payment Status Volume Chart
  6. 45-Day Upcoming Payment Calendar
  - **Financial Insights**: Unused/rarely used service detection, duplicate category detection, month-over-month spend comparison, and an interactive **Potential Savings Simulator**.
- **Reports & Exports**: Filterable Monthly & Yearly reports with **CSV export (Pandas)** and **PDF expense statements (ReportLab)**.
- **Admin Console**: Role-protected (`/admin/`) system analytics, user activation/suspension, category management, and application settings—without exposing private user payment details unnecessarily.
- **SaaS UI/UX**: Responsive collapsible sidebar, Light & Dark mode persisted per user, toast notifications, and confirmation modals.

---

## 2. Project Folder Structure

```text
subscription_tracker/
├── app.py                  # Flask application factory, APScheduler setup, error handlers
├── config.py               # Base & Testing configurations (.env support)
├── extensions.py           # SQLAlchemy, LoginManager, CSRFProtect, SQLite FK pragma
├── models.py               # ORM models (7 tables with PK, FK, CheckConstraints)
├── init_db.py              # Schema initializer + default categories & app settings
├── seed_data.py            # Demo users + 17 sample subscriptions + payment history + reminders
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── README.md               # Documentation, architecture, test cases & MCA viva prep
├── routes/
│   ├── auth.py             # Auth, forgot password, profile, preferences, theme API
│   ├── dashboard.py        # Landing page & user dashboard
│   ├── subscriptions.py    # Subscription CRUD, search/filter, usage logging
│   ├── payments.py         # Payment history, upcoming schedule, mark paid & advance date
│   ├── reminders.py        # Reminder inbox, refresh check, mark read
│   ├── analytics.py        # Analytics charts API, insights, CSV & PDF exports
│   └── admin.py            # Admin console, user toggle, category CRUD, app settings
├── services/
│   ├── billing.py          # Monthly/yearly normalization & renewal date advancement
│   ├── insights.py         # Unused detection, duplicate categories, MoM & savings
│   ├── reminder_service.py # Reminder classification, deduplication & optional SMTP
│   └── report_service.py   # Pandas CSV serialization & ReportLab PDF generation
├── templates/              # 17 Bootstrap 5 Jinja2 HTML templates
├── static/
│   ├── css/style.css       # SaaS light/dark theme design system
│   ├── js/main.js          # Theme switcher, modals, toasts, live cost preview & simulator
│   ├── js/charts.js        # Chart.js dynamic fetch & rendering
│   └── images/logo.svg     # Vector brand logo
├── tests/
│   └── test_app.py         # Automated unittest suite (7 test groups)
└── instance/
    └── subscription_tracker.db
```

---

## 3. Windows PowerShell & VS Code Installation & Execution

Open the `subscription_tracker` folder in **Visual Studio Code**, launch a **Windows PowerShell** terminal, and run:

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python init_db.py
python seed_data.py
python app.py
```

Open your browser and navigate to:
- **Application URL**: `http://127.0.0.1:5000`

### Demo Login Credentials
| Role | Email | Password |
| :--- | :--- | :--- |
| **Standard User** | `user@subpulse.local` | `User@123` |
| **Administrator** | `admin@subpulse.local` | `Admin@123` |

*(A secondary user `priya@subpulse.local` / `Priya@123` is also seeded to verify multi-user isolation.)*

---

## 4. Database Architecture

### Tables & Relationships
1. **`users`**: `id` (PK), `full_name`, `email` (UNIQUE), `password_hash`, `role` (`'user'|'admin'`), `is_active_account`, `phone`, `bio`, `created_at`, `last_login_at`
2. **`categories`**: `id` (PK), `name` (UNIQUE), `slug` (UNIQUE), `icon`, `color`, `description`, `is_system`, `created_at`
3. **`subscriptions`**: `id` (PK), `user_id` (FK -> `users.id` CASCADE), `category_id` (FK -> `categories.id` RESTRICT), `service_name`, `amount` (`>= 0`), `billing_frequency`, `start_date`, `next_payment_date`, `previous_payment_date`, `payment_method`, `status`, `notes`, `service_logo`, `usage_frequency`, `last_used_date`
4. **`payment_history`**: `id` (PK), `user_id` (FK -> `users.id`), `subscription_id` (FK -> `subscriptions.id` CASCADE), `amount` (`>= 0`), `payment_date`, `due_date`, `payment_method`, `payment_status`, `transaction_ref`, `notes`
5. **`reminders`**: `id` (PK), `user_id` (FK -> `users.id`), `subscription_id` (FK -> `subscriptions.id` CASCADE), `reminder_type` (`7_day`, `3_day`, `1_day`, `due_today`, `overdue`), `title`, `message`, `due_date`, `is_read`, `email_sent`
6. **`user_settings`**: `id` (PK), `user_id` (UNIQUE FK -> `users.id`), `theme`, `currency_symbol`, `monthly_budget` (`>= 0`), `email_reminders_enabled`, `remind_7_days`, `remind_3_days`, `remind_1_day`, `remind_due_today`, `remind_overdue`
7. **`app_settings`**: `id` (PK), `key` (UNIQUE), `value`, `description`, `updated_at`

```mermaid
erDiagram
    USERS ||--o{ SUBSCRIPTIONS : owns
    USERS ||--o{ PAYMENT_HISTORY : logs
    USERS ||--o{ REMINDERS : receives
    USERS ||--|| USER_SETTINGS : configures
    CATEGORIES ||--o{ SUBSCRIPTIONS : classifies
    SUBSCRIPTIONS ||--o{ PAYMENT_HISTORY : generates
    SUBSCRIPTIONS ||--o{ REMINDERS : triggers
```

---

## 5. Project Architecture Diagram

```mermaid
flowchart LR
    Browser["Browser UI (Bootstrap 5 + Chart.js + JS)"] -->|HTTP + CSRF| Flask["Flask Blueprints (routes/)"]
    Flask --> Services["Business Logic (services/)"]
    Services --> Billing["billing.py (Cost & Date Engine)"]
    Services --> Insights["insights.py (Unused & Duplicate Analysis)"]
    Services --> Reminders["reminder_service.py (APScheduler + Alerts)"]
    Services --> Reports["report_service.py (Pandas CSV + ReportLab PDF)"]
    Flask --> ORM["SQLAlchemy ORM (models.py)"]
    Services --> ORM
    ORM --> SQLite[("SQLite (instance/subscription_tracker.db)")]
    Scheduler["APScheduler Background Thread"] --> Reminders
```

---

## 6. Test Cases & Verified Results

Run the automated test suite:

```powershell
python -m unittest discover -s tests -v
```

| Test ID | Test Case | Expected Behavior | Result |
| :--- | :--- | :--- | :--- |
| TC-01 | User Registration, Login & Invalid Credentials | Creates hashed user + settings; rejects wrong password; logs into dashboard | **PASS** |
| TC-02 | Monthly & Yearly Expense Calculation | ₹199 + ₹119 + ₹149 = ₹467.00/mo & ₹5,604.00/yr; Daily/Weekly/Quarterly/Half-yearly/Yearly normalized accurately | **PASS** |
| TC-03 | Subscription CRUD & Renewal Advancement | Add, edit, mark paid (advances `next_payment_date` by frequency & logs `PaymentHistory`), and delete subscription | **PASS** |
| TC-04 | Automated Reminders & Financial Insights | Generates `overdue`, `due_today`, `1_day`, `3_day`, `7_day` without duplicates; flags unused & duplicate-category plans | **PASS** |
| TC-05 | Analytics API, CSV & PDF Exports | `/api/analytics/data` returns JSON series; CSV returns valid tabular data; PDF starts with `%PDF-` | **PASS** |
| TC-06 | User Isolation & Admin Authorization | User A gets `404` on User B's records and `403` on `/admin/`; Admin gets `200` on `/admin/` | **PASS** |
| TC-07 | Full Template Rendering Smoke Test | All public and authenticated pages render with HTTP `200` | **PASS** |

---

## 7. MCA Viva Questions and Answers

1. **Q: Why did you choose Flask with Blueprints instead of a single `app.py` file?**  
   **A:** Flask Blueprints modularize routes by domain (`auth`, `dashboard`, `subscriptions`, `payments`, `reminders`, `analytics`, `admin`), improving maintainability, separation of concerns, and testability through an application factory (`create_app()`).

2. **Q: How are recurring subscription expenses normalized across different billing frequencies?**  
   **A:** Each frequency maps to an annual multiplier (`Daily: 365`, `Weekly: 52`, `Monthly: 12`, `Quarterly: 4`, `Half-yearly: 2`, `Yearly: 1`). Yearly cost = `amount × multiplier`, and Monthly equivalent = `yearly_cost / 12`, ensuring `monthly × 12` stays mathematically consistent with annual spend.

3. **Q: How do you handle month-end edge cases when advancing `next_payment_date`?**  
   **A:** Using `python-dateutil`'s `relativedelta(months=1)` safely handles uneven month lengths (e.g., Jan 31 advances to Feb 28/29 instead of crashing or drifting).

4. **Q: How are user passwords and forms secured in the application?**  
   **A:** Passwords are salted and hashed with Werkzeug's `generate_password_hash` (PBKDF2-SHA256) and verified with `check_password_hash`. All state-changing forms and JSON APIs are protected against CSRF via `Flask-WTF` `CSRFProtect`.

5. **Q: How do you guarantee one user cannot access or delete another user's subscriptions?**  
   **A:** Every query on `Subscription`, `PaymentHistory`, and `Reminder` scopes explicitly with `filter_by(id=..., user_id=current_user.id).first_or_404()`, returning `404` on unauthorized IDs, while admin routes use an `@admin_required` decorator returning `403` for non-admins.

6. **Q: How are foreign key constraints enforced in SQLite?**  
   **A:** SQLite disables foreign key enforcement by default per connection. In `extensions.py`, a SQLAlchemy `@event.listens_for(Engine, "connect")` listener runs `PRAGMA foreign_keys=ON` on every connection.

7. **Q: How does the automated reminder system avoid sending duplicate notifications?**  
   **A:** Before inserting a `Reminder`, `generate_reminders()` checks if an entry already exists for the tuple `(user_id, subscription_id, reminder_type, due_date)`. APScheduler runs periodically without creating duplicate alerts for the same billing cycle.

8. **Q: Why does `app.py` check `WERKZEUG_RUN_MAIN` before starting APScheduler?**  
   **A:** In Flask debug mode, Werkzeug spawns a parent watcher process and a child reloader process. Checking `WERKZEUG_RUN_MAIN == "true"` prevents APScheduler from starting twice in two processes.

9. **Q: How are CSV and PDF reports generated?**  
   **A:** `services/report_service.py` uses `Pandas` DataFrames (`to_csv`) for structured UTF-8 CSV exports and `ReportLab`'s `SimpleDocTemplate` + styled `Table` flowables for formatted multi-section A4 PDF statements.

10. **Q: How does the application detect wasted spending without cancelling real subscriptions?**  
    **A:** `services/insights.py` inspects user-reported `usage_frequency` (`Unused` / `Rarely`) and `last_used_date` (> 45 days stale), groups active subscriptions sharing the same category to highlight duplicates, and feeds an interactive client-side Savings Simulator.

11. **Q: Why does the Admin Dashboard restrict access to private payment details?**  
    **A:** Following least-privilege and data-minimization principles, the Admin Console displays aggregate platform metrics (user count, active subscription volume, category counts, account status) rather than exposing individual users' private transaction notes or payment methods.

12. **Q: How is SQL injection prevented?**  
    **A:** All database reads and writes go through SQLAlchemy ORM parameterized queries (`filter_by`, `ilike` bound parameters), never raw string-concatenated SQL.

13. **Q: How is the light/dark theme persisted across sessions?**  
    **A:** Toggling the theme updates `data-theme` on `<html>`, saves to `localStorage` for instant load, and sends an authenticated CSRF-protected `POST /api/theme` request to save the preference in `user_settings.theme`.

14. **Q: What happens when a user clicks "Mark Paid & Renew" on an upcoming subscription?**  
    **A:** The backend updates any matching `Pending` `PaymentHistory` row to `Paid` (or inserts a new `Paid` record), sets `previous_payment_date`, advances `next_payment_date` to the next cycle, marks current-cycle reminders read, and refreshes reminders.

15. **Q: How could this project be scaled for cloud production in the future?**  
    **A:** Switch `DATABASE_URL` in `.env` from SQLite to PostgreSQL, run Flask behind Gunicorn/Waitress, move APScheduler to a dedicated Celery/RQ worker, and configure SMTP credentials in `.env` for live email reminders.
