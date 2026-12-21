"""Turns a trip request into a plan: day-by-day itinerary + cost estimate.

Uses Claude (Anthropic API) with a forced tool call so the answer always comes
back as structured data. With no API key it falls back to a simple demo plan,
so the app still works for screenshots and offline use.
"""
from __future__ import annotations

import math
import os

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
COST_KEYS = ["flights", "lodging", "food", "activities", "local_transport", "misc"]

_num = {"type": "number"}
TOOL = {
    "name": "save_trip_plan",
    "description": "Save the finished trip plan.",
    "input_schema": {
        "type": "object",
        "required": ["title", "tagline", "costs", "itinerary", "tips"],
        "properties": {
            "title": {"type": "string", "description": "Short catchy trip name"},
            "tagline": {"type": "string", "description": "One sentence capturing the vibe"},
            "costs": {
                "type": "object",
                "description": "Realistic USD totals for the WHOLE group",
                "required": COST_KEYS,
                "properties": {k: _num for k in COST_KEYS},
            },
            "itinerary": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["day", "theme", "items"],
                    "properties": {
                        "day": {"type": "integer"},
                        "theme": {"type": "string"},
                        "items": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["time", "name", "description", "est_cost"],
                                "properties": {
                                    "time": {"type": "string", "enum": ["Morning", "Afternoon", "Evening"]},
                                    "name": {"type": "string"},
                                    "description": {"type": "string"},
                                    "est_cost": _num,
                                },
                            },
                        },
                    },
                },
            },
            "tips": {"type": "array", "items": {"type": "string"}},
        },
    },
}

SYSTEM = (
    "You are an expert travel planner. Build a realistic, specific trip plan with real "
    "places and neighborhoods. Costs are USD totals for the whole group, matched to the "
    "budget style. Make sure the traveler's requested activity is included, and match "
    "the requested vibes in pacing and choices. Include one itinerary entry per day."
)


def build_prompt(req: dict) -> str:
    return (
        f"Destination: {req['destination']}\nTrip length: {req['days']} days, starting {req['start']}\n"
        f"Travelers: {req['travelers']}\nTraveling from: {req.get('origin') or 'a US city (assume)'}\n"
        f"Budget style: {req['budget_level']}\nVibes: {', '.join(req['vibes'])}\n"
        f"Must-do activity: {req.get('activity') or 'none specified'}"
    )


def parse_tool_response(resp) -> dict:
    for block in resp.content:
        if getattr(block, "type", None) == "tool_use":
            return dict(block.input)
    raise ValueError("The AI response did not contain a trip plan.")


def normalize(plan: dict, days: int) -> dict:
    """Make sure every field exists and costs are numbers."""
    plan["costs"] = {k: max(0.0, float(plan.get("costs", {}).get(k, 0) or 0)) for k in COST_KEYS}
    plan.setdefault("title", "My trip")
    plan.setdefault("tagline", "")
    plan["itinerary"] = list(plan.get("itinerary") or [])[:days]
    plan["tips"] = list(plan.get("tips") or [])
    return plan


def offline_plan(req: dict) -> dict:
    """Simple demo plan used when no API key is available."""
    lvl, d, n = req["budget_level"], req["days"], req["travelers"]
    rooms = math.ceil(n / 2)
    rate = lambda a, b, c: {"Budget": a, "Moderate": b, "Luxury": c}[lvl]
    costs = {
        "flights": rate(300, 450, 900) * n,
        "lodging": rate(90, 170, 380) * rooms * max(d - 1, 1),
        "food": rate(45, 85, 170) * n * d,
        "activities": rate(30, 65, 140) * n * d,
        "local_transport": rate(10, 20, 45) * n * d,
    }
    costs["misc"] = round(sum(costs.values()) * 0.05)
    vibe = req["vibes"][0].lower() if req["vibes"] else "relaxed"
    want = req.get("activity") or "explore at your own pace"
    days = [
        {"day": i, "theme": f"Day {i} in {req['destination']}", "items": [
            {"time": "Morning", "name": "Slow start", "description": f"Breakfast and a {vibe} wander nearby.", "est_cost": 15 * n},
            {"time": "Afternoon", "name": want.capitalize() if i == 1 else "Main adventure", "description": "Your headline activity for the trip.", "est_cost": 40 * n},
            {"time": "Evening", "name": "Dinner out", "description": "Pick a local favorite.", "est_cost": 35 * n},
        ]} for i in range(1, d + 1)
    ]
    return {
        "title": f"{req['destination']}: {vibe} escape",
        "tagline": "Demo plan with estimated costs. Add an API key for a fully personalized itinerary.",
        "costs": costs, "itinerary": days,
        "tips": ["Book lodging and flights early for better prices.", "Re-check costs closer to your trip."],
    }


def plan_trip(req: dict, api_key: str | None):
    """Returns (plan, source, error). source is 'ai' or 'demo'."""
    if not api_key:
        return normalize(offline_plan(req), req["days"]), "demo", None
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=api_key)
        resp = client.messages.create(
            model=MODEL, max_tokens=6000, system=SYSTEM, tools=[TOOL],
            tool_choice={"type": "tool", "name": "save_trip_plan"},
            messages=[{"role": "user", "content": build_prompt(req)}],
        )
        return normalize(parse_tool_response(resp), req["days"]), "ai", None
    except Exception as err:  # network, auth, bad response...
        return normalize(offline_plan(req), req["days"]), "demo", f"AI planning failed ({type(err).__name__}); showing a demo plan instead."
