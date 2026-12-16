"""Data models and loading helpers.

All times are stored as integer minutes since midnight (e.g. 09:30 -> 570),
which keeps the scheduling math simple.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd


def parse_time(text: str) -> int:
    """Convert 'HH:MM' to minutes since midnight."""
    try:
        hours, minutes = text.strip().split(":")
        hours, minutes = int(hours), int(minutes)
    except ValueError:
        raise ValueError(f"Invalid time '{text}': use HH:MM, like 09:30.") from None
    if not (0 <= hours <= 23 and 0 <= minutes <= 59):
        raise ValueError(f"Invalid time '{text}': hours 0-23, minutes 0-59.")
    return hours * 60 + minutes


def format_time(minutes: float) -> str:
    """Convert minutes since midnight to 'HH:MM' (rounded to nearest minute)."""
    total = int(round(minutes))
    return f"{total // 60:02d}:{total % 60:02d}"


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    duration_min: int      # how long you plan to stay
    open_min: int          # opening time, minutes since midnight
    close_min: int         # closing time, minutes since midnight
    priority: int = 1      # used later for the orienteering variant


@dataclass(frozen=True)
class Trip:
    start_name: str
    start_lat: float
    start_lon: float
    start_time_min: int


def load_places(csv_path: str | Path) -> list[Place]:
    """Load places from a CSV with columns:
    name, lat, lon, duration_min, open, close, priority
    """
    df = pd.read_csv(csv_path)
    places = []
    for row in df.itertuples(index=False):
        places.append(
            Place(
                name=row.name,
                lat=float(row.lat),
                lon=float(row.lon),
                duration_min=int(row.duration_min),
                open_min=parse_time(row.open),
                close_min=parse_time(row.close),
                priority=int(row.priority),
            )
        )
    return places
