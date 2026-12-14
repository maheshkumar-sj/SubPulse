from collections import defaultdict
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta


def build_subscription_insights(user_id: int, subscriptions, payments, monthly_budget: float = 5000.0) -> dict:
    """Compute financial & usage insights for a user's subscriptions and payments."""
    active_subs = [s for s in subscriptions if s.status == "Active"]
    today = date.today()

    # 1. Most expensive active subscription (by monthly equivalent)
    most_expensive = max(active_subs, key=lambda s: s.monthly_cost) if active_subs else None

    # 2. Annual spending per service sorted descending
    annual_breakdown = sorted(
        [
            {
                "id": s.id,
                "service_name": s.service_name,
                "category": s.category.name if s.category else "Other",
                "billing_frequency": s.billing_frequency,
                "amount": s.amount,
                "monthly_cost": s.monthly_cost,
                "yearly_cost": s.yearly_cost,
                "usage_frequency": s.usage_frequency,
            }
            for s in active_subs
        ],
        key=lambda item: item["yearly_cost"],
        reverse=True,
    )

    # 3. Unused or rarely used active subscriptions
    stale_cutoff = today - timedelta(days=45)
    unused_subs = []
    for s in active_subs:
        is_stale_date = s.last_used_date is not None and s.last_used_date <= stale_cutoff
        if s.usage_frequency in ("Unused", "Rarely") or is_stale_date:
            unused_subs.append(s)

    potential_unused_monthly = round(sum(s.monthly_cost for s in unused_subs), 2)
    potential_unused_yearly = round(sum(s.yearly_cost for s in unused_subs), 2)

    # 4. Duplicate services in the same category (2+ active subs in same category)
    by_category = defaultdict(list)
    for s in active_subs:
        cat_name = s.category.name if s.category else "Other"
        by_category[cat_name].append(s)

    duplicate_groups = []
    for cat_name, subs in by_category.items():
        if len(subs) > 1:
            sorted_subs = sorted(subs, key=lambda x: x.monthly_cost, reverse=True)
            total_cat_monthly = round(sum(x.monthly_cost for x in sorted_subs), 2)
            # Potential savings if keeping only the primary (or cheapest/most-used)
            duplicate_savings_monthly = round(
                sum(x.monthly_cost for x in sorted_subs[1:]), 2
            )
            duplicate_groups.append(
                {
                    "category": cat_name,
                    "count": len(sorted_subs),
                    "subscriptions": sorted_subs,
                    "total_monthly": total_cat_monthly,
                    "potential_savings_monthly": duplicate_savings_monthly,
                }
            )

    # 5. Current month vs previous month actual paid expenses
    first_of_this_month = today.replace(day=1)
    first_of_prev_month = first_of_this_month - relativedelta(months=1)
    end_of_prev_month = first_of_this_month - timedelta(days=1)

    current_month_paid = round(
        sum(
            p.amount
            for p in payments
            if p.payment_status == "Paid"
            and p.payment_date >= first_of_this_month
            and p.payment_date <= today
        ),
        2,
    )
    prev_month_paid = round(
        sum(
            p.amount
            for p in payments
            if p.payment_status == "Paid"
            and p.payment_date >= first_of_prev_month
            and p.payment_date <= end_of_prev_month
        ),
        2,
    )

    if prev_month_paid > 0:
        mom_delta = round(current_month_paid - prev_month_paid, 2)
        mom_pct = round((mom_delta / prev_month_paid) * 100.0, 1)
    else:
        mom_delta = current_month_paid
        mom_pct = 0.0

    total_monthly_commitment = round(sum(s.monthly_cost for s in active_subs), 2)
    budget_pct = (
        round((total_monthly_commitment / monthly_budget) * 100.0, 1)
        if monthly_budget and monthly_budget > 0
        else 0.0
    )

    return {
        "most_expensive": most_expensive,
        "annual_breakdown": annual_breakdown,
        "unused_subs": unused_subs,
        "potential_unused_monthly": potential_unused_monthly,
        "potential_unused_yearly": potential_unused_yearly,
        "duplicate_groups": duplicate_groups,
        "current_month_paid": current_month_paid,
        "prev_month_paid": prev_month_paid,
        "mom_delta": mom_delta,
        "mom_pct": mom_pct,
        "total_monthly_commitment": total_monthly_commitment,
        "monthly_budget": monthly_budget,
        "budget_pct": budget_pct,
    }
