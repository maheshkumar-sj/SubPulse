from datetime import date, timedelta
from dateutil.relativedelta import relativedelta


FREQUENCY_YEARLY_MULTIPLIERS = {
    "Daily": 365.0,
    "Weekly": 52.0,
    "Monthly": 12.0,
    "Quarterly": 4.0,
    "Half-yearly": 2.0,
    "Yearly": 1.0,
}


def calculate_yearly_equivalent(amount: float, billing_frequency: str) -> float:
    """Return annualized cost for a subscription amount and billing frequency."""
    if amount is None:
        return 0.0
    multiplier = FREQUENCY_YEARLY_MULTIPLIERS.get(billing_frequency, 12.0)
    return round(float(amount) * multiplier, 2)


def calculate_monthly_equivalent(amount: float, billing_frequency: str) -> float:
    """Return monthly equivalent cost derived consistently from annual cost."""
    yearly = calculate_yearly_equivalent(amount, billing_frequency)
    return round(yearly / 12.0, 2)


def advance_next_payment_date(current_date: date, billing_frequency: str) -> date:
    """Calculate the next billing date from current_date based on frequency."""
    if billing_frequency == "Daily":
        return current_date + timedelta(days=1)
    if billing_frequency == "Weekly":
        return current_date + timedelta(weeks=1)
    if billing_frequency == "Monthly":
        return current_date + relativedelta(months=1)
    if billing_frequency == "Quarterly":
        return current_date + relativedelta(months=3)
    if billing_frequency == "Half-yearly":
        return current_date + relativedelta(months=6)
    if billing_frequency == "Yearly":
        return current_date + relativedelta(years=1)
    return current_date + relativedelta(months=1)


def compute_subscription_metrics(subscriptions) -> dict:
    """Compute core KPI metrics for a user's subscriptions."""
    active_subs = [s for s in subscriptions if s.status == "Active"]
    expired_subs = [s for s in subscriptions if s.status == "Expired"]
    cancelled_subs = [s for s in subscriptions if s.status == "Cancelled"]
    paused_subs = [s for s in subscriptions if s.status == "Paused"]

    total_monthly = round(sum(s.monthly_cost for s in active_subs), 2)
    total_yearly = round(sum(s.yearly_cost for s in active_subs), 2)
    avg_monthly = round(total_monthly / len(active_subs), 2) if active_subs else 0.0

    most_expensive = (
        max(active_subs, key=lambda s: s.monthly_cost) if active_subs else None
    )

    today = date.today()
    upcoming_window = today + timedelta(days=14)
    upcoming_subs = sorted(
        [
            s
            for s in active_subs
            if s.next_payment_date is not None and s.next_payment_date <= upcoming_window
        ],
        key=lambda s: s.next_payment_date,
    )

    return {
        "total_count": len(subscriptions),
        "active_count": len(active_subs),
        "expired_count": len(expired_subs),
        "cancelled_count": len(cancelled_subs),
        "paused_count": len(paused_subs),
        "total_monthly": total_monthly,
        "total_yearly": total_yearly,
        "avg_monthly": avg_monthly,
        "most_expensive": most_expensive,
        "upcoming_count": len(upcoming_subs),
        "upcoming_subs": upcoming_subs,
    }
