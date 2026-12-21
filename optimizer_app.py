"""Streamlit interface for the Itinerary Optimizer.

Run with:  streamlit run app.py
"""
from __future__ import annotations

from pathlib import Path

import folium
import pandas as pd
import streamlit as st

from src import brute_force, ortools_solver
from src.distance import build_time_matrix
from src.models import Place, Trip, format_time, parse_time
from src.schedule import DEFAULT_WAIT_WEIGHT, Schedule

SAMPLE_CSV = Path(__file__).parent / "data" / "sample_places.csv"
COLUMNS = ["name", "lat", "lon", "duration_min", "open", "close", "priority"]

st.set_page_config(page_title="Itinerary Optimizer", page_icon="🗺️", layout="wide")
st.title("🗺️ Itinerary Optimizer")
st.caption(
    "Enter the places you want to visit and when they're open. "
    "The solver finds the order that minimizes travel and waiting."
)

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Trip settings")
    start_name = st.text_input("Starting point name", "Start")
    start_lat = st.number_input("Start latitude", value=35.3071, format="%.4f")
    start_lon = st.number_input("Start longitude", value=-80.7352, format="%.4f")
    start_time = st.text_input("Start time (HH:MM)", "08:30")

    st.header("Solver")
    solver_name = st.radio("Solver", ["OR-Tools (recommended)", "Brute force (max 10 places)"])
    wait_weight = st.slider(
        "Waiting penalty", 0.0, 1.0, DEFAULT_WAIT_WEIGHT, 0.05,
        help="How bad is one minute of waiting compared to one minute of travel? "
             "0 = waiting is free, 1 = just as bad as driving.",
    )
    finish_by_close = st.checkbox(
        "Visits must finish before closing time",
        help="Off: a visit only has to START before closing.",
    )
    speed = st.slider("Average travel speed (km/h)", 10, 90, 40)

# ------------------------------------------------------------------ places
st.subheader("Places")
uploaded = st.file_uploader("Load places from a CSV (optional)", type="csv")
if uploaded is not None:
    default_df = pd.read_csv(uploaded)
elif SAMPLE_CSV.exists():
    default_df = pd.read_csv(SAMPLE_CSV)
else:
    default_df = pd.DataFrame(columns=COLUMNS)

missing = [c for c in COLUMNS if c not in default_df.columns]
if missing:
    st.error(f"CSV is missing columns: {', '.join(missing)}")
    st.stop()

places_df = st.data_editor(
    default_df[COLUMNS],
    num_rows="dynamic",
    width="stretch",
    key="places_editor",
    column_config={
        "duration_min": st.column_config.NumberColumn("duration (min)", min_value=1, step=5),
        "open": st.column_config.TextColumn("open (HH:MM)"),
        "close": st.column_config.TextColumn("close (HH:MM)"),
        "priority": st.column_config.NumberColumn("priority", min_value=1, max_value=5),
    },
)


def read_places(df: pd.DataFrame) -> list[Place]:
    """Convert the table into Place objects, with friendly error messages."""
    places = []
    for i, row in df.iterrows():
        if pd.isna(row["name"]) or str(row["name"]).strip() == "":
            continue
        label = f"Row {i + 1} ({row['name']})"
        try:
            place = Place(
                name=str(row["name"]).strip(),
                lat=float(row["lat"]),
                lon=float(row["lon"]),
                duration_min=int(row["duration_min"]),
                open_min=parse_time(str(row["open"])),
                close_min=parse_time(str(row["close"])),
                priority=int(row["priority"]) if not pd.isna(row["priority"]) else 1,
            )
        except (ValueError, TypeError) as err:
            raise ValueError(f"{label}: {err}") from None
        if place.close_min < place.open_min:
            raise ValueError(f"{label}: closing time is before opening time.")
        places.append(place)
    return places


def build_map(trip: Trip, schedule: Schedule) -> str:
    points = [(trip.start_lat, trip.start_lon)] + [(s.place.lat, s.place.lon) for s in schedule.stops]
    m = folium.Map(location=points[0], zoom_start=12, control_scale=True)
    folium.PolyLine(points, color="#2563eb", weight=4, opacity=0.8).add_to(m)
    folium.Marker(
        points[0], tooltip=f"{trip.start_name} (start)", icon=folium.Icon(color="green", icon="home")
    ).add_to(m)
    for n, stop in enumerate(schedule.stops, start=1):
        folium.Marker(
            (stop.place.lat, stop.place.lon),
            tooltip=f"{n}. {stop.place.name} ({format_time(stop.start)}-{format_time(stop.end)})",
            icon=folium.DivIcon(
                html=(
                    '<div style="background:#2563eb;color:white;border-radius:50%;'
                    'width:26px;height:26px;line-height:26px;text-align:center;'
                    f'font-weight:bold;border:2px solid white">{n}</div>'
                ),
                icon_size=(26, 26),
                icon_anchor=(13, 13),
            ),
        ).add_to(m)
    m.fit_bounds(points)
    return m._repr_html_()


# ------------------------------------------------------------------ solve
if st.button("Optimize itinerary", type="primary"):
    try:
        trip = Trip(start_name, start_lat, start_lon, parse_time(start_time))
        places = read_places(places_df)
        if not places:
            raise ValueError("Add at least one place.")
        matrix = build_time_matrix(trip, places, speed_kmh=float(speed))

        if solver_name.startswith("Brute"):
            if len(places) > brute_force.MAX_PLACES:
                raise ValueError(
                    f"Brute force supports at most {brute_force.MAX_PLACES} places. "
                    "Switch to OR-Tools."
                )
            schedule = brute_force.solve(
                trip, places, matrix, finish_by_close, wait_weight
            )
        else:
            schedule = ortools_solver.solve(
                trip, places, matrix, finish_by_close, wait_weight, time_limit_s=3
            )
        st.session_state["result"] = (trip, schedule)
    except ValueError as err:
        st.session_state.pop("result", None)
        st.error(str(err))

# ------------------------------------------------------------------ results
if "result" in st.session_state:
    trip, schedule = st.session_state["result"]
    if schedule is None:
        st.warning(
            "No feasible itinerary: these time windows can't all be satisfied. "
            "Try an earlier start, shorter visits, or removing a place."
        )
    else:
        st.subheader("Your itinerary")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Stops", len(schedule.stops))
        c2.metric("Travel time", f"{schedule.total_travel_min:.0f} min")
        c3.metric("Waiting time", f"{schedule.total_wait_min:.0f} min")
        c4.metric("Finish time", format_time(schedule.end_time))

        table = pd.DataFrame(
            [
                {
                    "#": n,
                    "Place": s.place.name,
                    "Arrive": format_time(s.arrive),
                    "Visit": f"{format_time(s.start)} - {format_time(s.end)}",
                    "Open hours": f"{format_time(s.place.open_min)} - {format_time(s.place.close_min)}",
                    "Wait (min)": round(s.wait),
                }
                for n, s in enumerate(schedule.stops, start=1)
            ]
        )
        left, right = st.columns([2, 3])
        left.dataframe(table, hide_index=True, width="stretch")
        with right:
            st.iframe(build_map(trip, schedule), height=480)
