"""Savings math for trip planning (pure functions, easy to test)."""
from __future__ import annotations

PERIODS = {"Weekly": 52, "Every 2 weeks": 26, "Twice a month": 24, "Monthly": 12}


def net_per_paycheck(salary: float, tax_rate_pct: float, freq: str) -> float:
    return salary * (1 - tax_rate_pct / 100) / PERIODS[freq]


def paychecks_left(days_left: int, freq: str) -> int:
    return max(1, int(days_left * PERIODS[freq] / 365))


def savings_plan(total_cost, saved, days_left, trip_days, travelers, freq,
                 net_paycheck, annual_net, buffer_pct=10.0) -> dict:
    """Everything the app shows about funding one trip."""
    goal = total_cost * (1 + buffer_pct / 100)
    remaining = max(0.0, goal - saved)
    n = paychecks_left(days_left, freq)
    return {
        "goal": goal,
        "buffer": goal - total_cost,
        "remaining": remaining,
        "paychecks_left": n,
        "per_paycheck": remaining / n,
        "per_week": remaining / max(days_left / 7, 1),
        "per_month": remaining / max(days_left / 30.4, 1),
        "pct_of_paycheck": remaining / n / net_paycheck * 100 if net_paycheck > 0 else None,
        "per_person": goal / max(travelers, 1),
        "per_day": total_cost / max(trip_days, 1),
        "work_days": goal / (annual_net / 260) if annual_net > 0 else None,
        "progress": min(saved / goal, 1.0) if goal > 0 else 0.0,
    }


def affordability(need_per_paycheck, net_paycheck, monthly_expenses, freq) -> dict:
    """Compare what all trips need per paycheck with what's left after bills."""
    available = net_paycheck - monthly_expenses * 12 / PERIODS[freq]
    share = need_per_paycheck / available * 100 if available > 0 else None
    if share is None:
        status = "unknown"
    elif share <= 50:
        status = "comfortable"
    elif share <= 100:
        status = "tight"
    else:
        status = "over budget"
    return {"available": available, "share": share, "status": status}
