"""Wanderlist: AI trip planning, countdowns, and savings plans.

Run with:  streamlit run app.py
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime, timedelta
from html import escape as esc

import streamlit as st

from src import finance as fin
from src.ai_planner import COST_KEYS, plan_trip

st.set_page_config(page_title="Wanderlist", page_icon="🌸", layout="wide")

VIBES = {"Adventurous": "🧗", "Calm": "🍃", "Relaxing": "🏖️", "Romantic": "💕", "Foodie": "🍜",
         "Cultural": "🏛️", "Social": "🥂", "Nature": "🌿", "Family-friendly": "👨‍👩‍👧"}
COST_LABELS = {"flights": "✈️ Flights", "lodging": "🛏️ Lodging", "food": "🍽️ Food", "activities": "🎟️ Activities",
               "local_transport": "🚕 Local transport", "misc": "🧴 Misc"}
PAGES = ["🏠 Home", "✨ Plan a trip", "🧳 My trips", "💸 Money"]

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Caveat:wght@500;700&family=Nunito:wght@400;600;700&display=swap');
html, body, [class*="css"], .stMarkdown { font-family: 'Nunito', sans-serif; }
.hand { font-family: 'Caveat', cursive; color: #3f2f33; }
.card { background:#fff; border:1px solid #f1dfe0; border-radius:22px; padding:18px 20px;
        box-shadow:0 4px 18px rgba(201,112,123,.09); margin-bottom:12px; }
.hero { background:linear-gradient(115deg,#fff 35%,#fbe1dc 100%); position:relative; overflow:hidden; }
.hero svg { position:absolute; right:0; bottom:0; }
.pill { display:inline-block; padding:3px 11px; border-radius:999px; background:#fbeaea; color:#a8505b;
        font-size:.76rem; font-weight:700; margin:2px 4px 2px 0; }
.eyebrow { font-size:.7rem; letter-spacing:.12em; text-transform:uppercase; color:#c9707b; font-weight:700; }
.big { font-family:'Caveat',cursive; font-size:3.2rem; line-height:1; color:#c9707b; font-weight:700; }
.muted { color:#8a777b; font-size:.85rem; }
.stat { text-align:center; padding:14px 8px; }
.stat b { display:block; font-size:1.35rem; color:#3f2f33; }
.row { display:flex; align-items:center; justify-content:space-between; gap:12px; }
.bar { height:9px; border-radius:9px; background:#f6e3e3; overflow:hidden; margin:3px 0 10px; }
.bar i { display:block; height:100%; background:linear-gradient(90deg,#e7a0a6,#c9707b); border-radius:9px; }
[data-testid="stSidebar"] div[role="radiogroup"] label { padding:8px 12px; border-radius:12px; width:100%; }
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) { background:#f6dfe0; font-weight:700; }
[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child { display:none; }
.stButton > button { border-radius:999px; }
</style>""", unsafe_allow_html=True)

ss = st.session_state
ss.setdefault("trips", [])
ss.setdefault("page", PAGES[0])
ss.setdefault("profile", {"name": "", "salary": 0.0, "tax": 22.0, "freq": "Every 2 weeks",
                          "expenses": 0.0, "buffer": 10.0})


# ----------------------------------------------------------------- helpers
def money(x: float) -> str:
    return f"${x:,.0f}"


def total(t: dict) -> float:
    return sum(t["costs"].values())


def start_of(t: dict) -> date:
    return date.fromisoformat(t["start"])


def days_left(t: dict) -> int:
    return (start_of(t) - date.today()).days


def countdown(t: dict) -> tuple[str, str]:
    d = days_left(t)
    if d > 0:
        return str(d), f"more day{'s' if d != 1 else ''} until trip!"
    if d == 0:
        return "🎉", "Trip starts today!"
    if -t["days"] < d < 0:
        return "✈️", "Happening now"
    return "✓", "Trip completed"


def net_pc() -> float:
    p = ss.profile
    return fin.net_per_paycheck(p["salary"], p["tax"], p["freq"])


def plan_for(t: dict) -> dict | None:
    dl = days_left(t)
    if dl <= 0:
        return None
    p = ss.profile
    return fin.savings_plan(total(t), t["saved"], dl, t["days"], t["travelers"], p["freq"],
                            net_pc(), p["salary"] * (1 - p["tax"] / 100), p["buffer"])


def ring(pct: float, size: int = 72) -> str:
    r = size / 2 - 7
    c = 2 * 3.14159 * r
    h = size / 2
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            f'<circle cx="{h}" cy="{h}" r="{r}" fill="none" stroke="#f6e3e3" stroke-width="7"/>'
            f'<circle cx="{h}" cy="{h}" r="{r}" fill="none" stroke="#c9707b" stroke-width="7" stroke-linecap="round" '
            f'stroke-dasharray="{c:.1f}" stroke-dashoffset="{c * (1 - pct):.1f}" transform="rotate(-90 {h} {h})"/>'
            f'<text x="50%" y="50%" text-anchor="middle" dominant-baseline="central" font-size="{size // 5}" '
            f'font-weight="700" fill="#3f2f33">{int(pct * 100)}%</text></svg>')


def pills(t: dict) -> str:
    return "".join(f'<span class="pill">{VIBES.get(v, "✨")} {esc(v)}</span>' for v in t["vibes"])


def stat(label: str, value: str) -> str:
    return f'<div class="card stat"><span class="muted">{label}</span><b>{value}</b></div>'


def bars(costs: dict) -> str:
    tot = sum(costs.values()) or 1
    return "".join(
        f'<div class="row"><span>{COST_LABELS[k]}</span><b>{money(v)}</b></div>'
        f'<div class="bar"><i style="width:{v / tot * 100:.0f}%"></i></div>' for k, v in costs.items())


def trip_card(t: dict) -> str:
    big, sub = countdown(t)
    pl = plan_for(t)
    end = start_of(t) + timedelta(days=t["days"] - 1)
    save = f"Save <b>{money(pl['per_paycheck'])}</b> / paycheck" if pl else "Memories made 🌸"
    return (f'<div class="card"><div class="row"><div><div class="eyebrow">{esc(t["destination"])}</div>'
            f'<div class="hand" style="font-size:1.5rem">{esc(t["title"])}</div></div>{ring(pl["progress"] if pl else 1)}</div>'
            f'<div class="row" style="margin:6px 0"><div><span class="big">{big}</span><br><span class="muted">{sub}</span></div>'
            f'<div class="muted" style="text-align:right">{start_of(t):%b %d} – {end:%b %d, %Y}<br>{t["days"]} days · {t["travelers"]} traveler(s)</div></div>'
            f'{pills(t)}<div style="margin-top:8px">{save} · est. {money(total(t))}</div></div>')


def open_trip(trip_id: str) -> None:
    ss.selected, ss.page = trip_id, "🧳 My trips"


def goto(page: str) -> None:
    ss.page = page


def get_key() -> str | None:
    try:
        key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        key = None
    return key or os.environ.get("ANTHROPIC_API_KEY") or ss.get("user_key") or None


# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown('<div class="hand" style="font-size:2rem">🌸 Wanderlist</div>'
                '<div class="muted">plan it · save for it · live it</div>', unsafe_allow_html=True)
    st.radio("Navigate", PAGES, key="page", label_visibility="collapsed")
    st.divider()
    if not get_key() or ss.get("user_key"):
        st.text_input("Anthropic API key (optional)", type="password", key="user_key",
                      help="Enables AI-written itineraries. Kept only for this browser session.")
    if ss.trips:
        st.download_button("⬇️ Export trips", json.dumps(ss.trips, indent=2), "trips.json", "application/json")
    up = st.file_uploader("Import trips", type="json")
    if up is not None and ss.get("_imported") != up.file_id:
        try:
            data = json.load(up)
            ss.trips = [t for t in data if {"id", "destination", "start", "days", "costs"} <= set(t)]
            ss._imported = up.file_id
        except (ValueError, TypeError):
            st.error("That file isn't a valid trips export.")


# ----------------------------------------------------------------- pages
def home() -> None:
    hr = datetime.now().hour
    hello = "Good morning" if hr < 12 else "Good afternoon" if hr < 18 else "Good evening"
    name = f", <span style='color:#c9707b'>{esc(ss.profile['name'])}</span>" if ss.profile["name"] else ""
    st.markdown(
        f'<div class="card hero"><div class="eyebrow">{date.today():%A, %B %d}</div>'
        f'<div class="hand" style="font-size:2.6rem">{hello}{name}.</div>'
        f'<div class="muted">Small deposits, big adventures.</div><br><br>'
        '<svg width="230" height="130" viewBox="0 0 230 130"><circle cx="140" cy="62" r="30" fill="#f8d9a0"/>'
        '<path d="M0 130 Q60 60 130 100 T230 85 V130Z" fill="#cfe0c3"/><path d="M60 130 Q140 80 230 120 V130Z" fill="#a9c79c"/></svg></div>',
        unsafe_allow_html=True)

    trips = sorted(ss.trips, key=start_of)
    upcoming = [t for t in trips if days_left(t) > 0]
    plans = [plan_for(t) for t in upcoming]
    c = st.columns(4)
    c[0].markdown(stat("Trips planned", str(len(trips))), unsafe_allow_html=True)
    c[1].markdown(stat("Next adventure", f"{days_left(upcoming[0])} days" if upcoming else "—"), unsafe_allow_html=True)
    c[2].markdown(stat("Still to save", money(sum(p["remaining"] for p in plans))), unsafe_allow_html=True)
    c[3].markdown(stat("Per paycheck, all trips", money(sum(p["per_paycheck"] for p in plans))), unsafe_allow_html=True)

    st.markdown('<div class="hand" style="font-size:1.9rem">Your trips</div>', unsafe_allow_html=True)
    if not trips:
        st.markdown('<div class="card">No trips yet. Tell the planner where you want to go and it will build one.</div>',
                    unsafe_allow_html=True)
        st.button("✨ Plan my first trip", on_click=goto, args=("✨ Plan a trip",))
        return
    cols = st.columns(3)
    for i, t in enumerate(trips):
        with cols[i % 3]:
            st.markdown(trip_card(t), unsafe_allow_html=True)
            st.button("Open trip", key=f"open_{t['id']}", on_click=open_trip, args=(t["id"],), use_container_width=True)


def plan_page() -> None:
    st.markdown('<div class="hand" style="font-size:2.3rem">Where to next?</div>', unsafe_allow_html=True)
    with st.form("plan"):
        a, b = st.columns(2)
        dest = a.text_input("Where do you want to go?", placeholder="Cancún, Mexico")
        origin = b.text_input("Traveling from (optional)", placeholder="Chicago, IL")
        start = a.date_input("Trip starts", value=date.today() + timedelta(days=60), min_value=date.today())
        days = b.number_input("For how many days?", 1, 14, 5)
        trav = a.number_input("Travelers", 1, 12, 2)
        level = b.selectbox("Budget style", ["Budget", "Moderate", "Luxury"], index=1)
        vibes = st.multiselect("What's the vibe?", list(VIBES), default=["Relaxing"])
        act = st.text_input("I really want to…", placeholder="go jet skiing, hike a volcano, take a cooking class")
        go = st.form_submit_button("Plan my trip ✨", type="primary")
    if go:
        if not dest.strip():
            st.error("Tell me where you want to go first.")
        else:
            req = {"destination": dest.strip(), "start": start.isoformat(), "days": int(days), "travelers": int(trav),
                   "origin": origin.strip(), "budget_level": level, "vibes": vibes or ["Relaxing"], "activity": act.strip()}
            with st.spinner("Planning your trip…"):
                plan, source, err = plan_trip(req, get_key())
            if err:
                st.warning(err)
            ss.draft = {**req, "id": uuid.uuid4().hex[:8], "title": plan["title"], "tagline": plan["tagline"],
                        "costs": plan["costs"], "itinerary": plan["itinerary"], "tips": plan["tips"],
                        "source": source, "saved": 0.0, "level": level}
            ss.draft["vibes"] = req["vibes"]

    d = ss.get("draft")
    if d:
        st.markdown(f'<div class="card"><div class="eyebrow">{"AI plan" if d["source"] == "ai" else "Demo plan"}</div>'
                    f'<div class="hand" style="font-size:2rem">{esc(d["title"])}</div><div class="muted">{esc(d["tagline"])}</div>'
                    f'{pills(d)}<br><br><b>Estimated total: {money(total(d))}</b></div>', unsafe_allow_html=True)
        st.button("💾 Save to my trips", type="primary", on_click=save_draft)


def save_draft() -> None:
    ss.trips.append(ss.pop("draft"))
    ss.selected, ss.page = ss.trips[-1]["id"], "🧳 My trips"


def delete_trip(trip_id: str) -> None:
    ss.trips = [t for t in ss.trips if t["id"] != trip_id]


def trips_page() -> None:
    if not ss.trips:
        st.info("No trips yet. Plan one first!")
        st.button("✨ Plan a trip", on_click=goto, args=("✨ Plan a trip",))
        return
    ids = [t["id"] for t in ss.trips]
    sel = ss.get("selected") if ss.get("selected") in ids else ids[0]
    names = {t["id"]: f"{t['destination']} · {start_of(t):%b %d, %Y}" for t in ss.trips}
    ss.selected = st.selectbox("Trip", ids, index=ids.index(sel), format_func=names.get)
    t = next(t for t in ss.trips if t["id"] == ss.selected)

    big, sub = countdown(t)
    pl = plan_for(t)
    st.markdown(f'<div class="card hero"><div class="eyebrow">{esc(t["destination"])}</div>'
                f'<div class="hand" style="font-size:2.4rem">{esc(t["title"])}</div><div class="muted">{esc(t["tagline"])}</div>'
                f'{pills(t)}<div style="margin-top:10px"><span class="big">{big}</span> <span class="muted">{sub}</span></div></div>',
                unsafe_allow_html=True)

    left, right = st.columns([3, 2])
    with left:
        st.markdown('<div class="hand" style="font-size:1.7rem">Savings plan</div>', unsafe_allow_html=True)
        t["saved"] = st.number_input("Saved so far ($)", min_value=0.0, value=float(t["saved"]), step=25.0, key=f"saved_{t['id']}")
        pl = plan_for(t)
        if pl is None:
            st.success("This trip is underway or done. Hope it was wonderful! 🌸")
        else:
            nw = pl["pct_of_paycheck"]
            items = [("Goal (with buffer)", money(pl["goal"])), ("Still to save", money(pl["remaining"])),
                     ("Paychecks left", str(pl["paychecks_left"])), ("Save per paycheck", money(pl["per_paycheck"])),
                     ("Save per week", money(pl["per_week"])), ("Save per month", money(pl["per_month"])),
                     ("% of your paycheck", f"{nw:.0f}%" if nw is not None else "add income"),
                     ("Cost per person", money(pl["per_person"])), ("Cost per day", money(pl["per_day"])),
                     ("Work days to fund", f"{pl['work_days']:.1f}" if pl["work_days"] else "add income")]
            for row in range(0, len(items), 5):
                cols = st.columns(5)
                for col, (k, v) in zip(cols, items[row:row + 5]):
                    col.markdown(stat(k, v), unsafe_allow_html=True)
    with right:
        st.markdown(f'<div class="card"><div class="row"><div class="hand" style="font-size:1.5rem">Budget breakdown</div>'
                    f'{ring(pl["progress"] if pl else 1, 64)}</div>{bars(t["costs"])}'
                    f'<div class="row"><b>Total estimate</b><b>{money(total(t))}</b></div></div>', unsafe_allow_html=True)

    st.markdown('<div class="hand" style="font-size:1.7rem">Day by day</div>', unsafe_allow_html=True)
    for day in t["itinerary"]:
        with st.expander(f"Day {day['day']} · {day['theme']}", expanded=day["day"] == 1):
            for it in day["items"]:
                st.markdown(f"**{it['time']} · {it['name']}** (~{money(it['est_cost'])})  \n{it['description']}")
    for tip in t["tips"]:
        st.markdown(f"💡 {tip}")
    st.button("🗑️ Delete trip", on_click=delete_trip, args=(t["id"],))


def money_page() -> None:
    p = ss.profile
    st.markdown('<div class="hand" style="font-size:2.3rem">Your money</div>'
                '<div class="muted">Stays in this browser session only. Nothing is saved to a server.</div>', unsafe_allow_html=True)
    a, b = st.columns(2)
    p["name"] = a.text_input("Your first name (for the greeting)", p["name"])
    p["freq"] = b.selectbox("How often are you paid?", list(fin.PERIODS), index=list(fin.PERIODS).index(p["freq"]))
    p["salary"] = a.number_input("Annual salary / income ($)", 0.0, value=float(p["salary"]), step=1000.0)
    p["tax"] = b.number_input("Estimated tax rate (%)", 0.0, 60.0, float(p["tax"]), step=1.0)
    p["expenses"] = a.number_input("Monthly bills & essentials ($)", 0.0, value=float(p["expenses"]), step=50.0)
    p["buffer"] = b.number_input("Safety buffer on trip costs (%)", 0.0, 50.0, float(p["buffer"]), step=5.0)

    net = net_pc()
    upcoming = [t for t in ss.trips if days_left(t) > 0]
    need = sum(plan_for(t)["per_paycheck"] for t in upcoming)
    af = fin.affordability(need, net, p["expenses"], p["freq"])
    c = st.columns(4)
    c[0].markdown(stat("Take-home / paycheck", money(net)), unsafe_allow_html=True)
    c[1].markdown(stat("Left after bills", money(af["available"])), unsafe_allow_html=True)
    c[2].markdown(stat("Trips need / paycheck", money(need)), unsafe_allow_html=True)
    c[3].markdown(stat("Travel affordability", af["status"].title()), unsafe_allow_html=True)
    if af["share"] is not None:
        st.progress(min(af["share"] / 100, 1.0), text=f"Your trips use {af['share']:.0f}% of what's left after bills each paycheck")
    if upcoming:
        import pandas as pd
        rows = []
        for t in sorted(upcoming, key=start_of):
            pl = plan_for(t)
            rows.append({"Trip": t["destination"], "Days left": days_left(t), "Goal": money(pl["goal"]),
                         "Saved": money(t["saved"]), "Per paycheck": money(pl["per_paycheck"]),
                         "% of paycheck": f"{pl['pct_of_paycheck']:.0f}%" if pl["pct_of_paycheck"] is not None else "—"})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


{"🏠 Home": home, "✨ Plan a trip": plan_page, "🧳 My trips": trips_page, "💸 Money": money_page}[ss.page]()
