"""Turn a visiting order into a timed schedule, checking time windows."""
from __future__ import annotations

from dataclasses import dataclass

from .models import Place, Trip, format_time


@dataclass(frozen=True)
class Stop:
    place: Place
    arrive: float      # when you reach the place
    start: float       # when the visit begins (after waiting, if early)
    end: float         # when the visit ends
    wait: float        # minutes spent waiting for it to open


@dataclass(frozen=True)
class Schedule:
    stops: list[Stop]
    total_travel_min: float
    total_wait_min: float
    end_time: float


def simulate(
    order: tuple[int, ...],
    trip: Trip,
    places: list[Place],
    matrix: list[list[float]],
    require_finish_by_close: bool = False,
) -> Schedule | None:
    """Simulate visiting places in `order` (indices into `places`, 0-based).

    Returns a Schedule, or None if any time window is violated.

    Rules:
      * Arriving before opening means waiting until it opens.
      * The visit must START by the closing time. If
        `require_finish_by_close` is True, it must also FINISH by closing.
    """
    time = float(trip.start_time_min)
    prev = 0  # matrix index 0 = start location
    stops: list[Stop] = []
    total_travel = 0.0
    total_wait = 0.0

    for idx in order:
        place = places[idx]
        leg = matrix[prev][idx + 1]
        arrive = time + leg
        start = max(arrive, place.open_min)
        end = start + place.duration_min

        if start > place.close_min:
            return None
        if require_finish_by_close and end > place.close_min:
            return None

        wait = start - arrive
        stops.append(Stop(place, arrive, start, end, wait))
        total_travel += leg
        total_wait += wait
        time = end
        prev = idx + 1

    return Schedule(stops, total_travel, total_wait, time)


def format_schedule(schedule: Schedule, trip: Trip) -> str:
    """Pretty-print a schedule for the terminal."""
    lines = [f"Start: {format_time(trip.start_time_min)}  {trip.start_name}", ""]
    for s in schedule.stops:
        p = s.place
        note = f"  [waited {s.wait:.0f} min]" if s.wait >= 0.5 else ""
        lines.append(
            f"{format_time(s.start)} - {format_time(s.end)}   {p.name:<32}"
            f"(open {format_time(p.open_min)}-{format_time(p.close_min)}){note}"
        )
    lines += [
        "",
        f"Total travel time: {schedule.total_travel_min:.0f} min",
        f"Total waiting time: {schedule.total_wait_min:.0f} min",
        f"Finished at: {format_time(schedule.end_time)}",
    ]
    return "\n".join(lines)
