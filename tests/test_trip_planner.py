from types import SimpleNamespace

import pytest

from src import finance as fin
from src.ai_planner import COST_KEYS, normalize, offline_plan, parse_tool_response, plan_trip

REQ = {"destination": "Cancún", "days": 4, "start": "2027-03-05", "travelers": 2,
       "origin": "", "budget_level": "Moderate", "vibes": ["Relaxing"], "activity": "jet skiing"}


def test_net_and_paychecks():
    assert fin.net_per_paycheck(52000, 20, "Every 2 weeks") == pytest.approx(1600)
    assert fin.paychecks_left(70, "Every 2 weeks") == 4
    assert fin.paychecks_left(3, "Monthly") == 1


def test_savings_plan_math():
    p = fin.savings_plan(1000, 0, 70, 5, 2, "Every 2 weeks", 1500, 39000, 10)
    assert p["goal"] == pytest.approx(1100)
    assert p["per_paycheck"] == pytest.approx(275)
    assert p["per_person"] == pytest.approx(550)
    assert p["pct_of_paycheck"] == pytest.approx(275 / 1500 * 100)


def test_savings_plan_no_income_and_fully_saved():
    p = fin.savings_plan(1000, 5000, 30, 5, 1, "Weekly", 0, 0)
    assert p["remaining"] == 0 and p["progress"] == 1.0
    assert p["pct_of_paycheck"] is None and p["work_days"] is None


def test_affordability_status():
    assert fin.affordability(100, 1500, 1000, "Every 2 weeks")["status"] == "comfortable"
    assert fin.affordability(2000, 1500, 1000, "Every 2 weeks")["status"] == "over budget"


def test_offline_plan_shape():
    plan = normalize(offline_plan(REQ), REQ["days"])
    assert len(plan["itinerary"]) == 4 and set(plan["costs"]) == set(COST_KEYS)
    assert sum(plan["costs"].values()) > 0


def test_plan_trip_without_key_uses_demo():
    plan, source, err = plan_trip(REQ, None)
    assert source == "demo" and err is None and plan["title"]


def test_parse_tool_response():
    resp = SimpleNamespace(content=[SimpleNamespace(type="text"), SimpleNamespace(type="tool_use", input={"title": "X"})])
    assert parse_tool_response(resp) == {"title": "X"}
    with pytest.raises(ValueError):
        parse_tool_response(SimpleNamespace(content=[]))
