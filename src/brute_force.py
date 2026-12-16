"""Baseline solver: try every ordering and keep the best feasible one.

This is O(n!) so it's only usable for small inputs (n <= ~10), but it is
guaranteed optimal, which makes it the reference answer for testing the
faster solvers added later.

Objective: minimize  travel_time + wait_weight * wait_time
(tie-break: earliest finish).
"""
from __future__ import annotations

import argparse
from itertools import permutations

from .distance import build_time_matrix
from .models import Place, Trip, load_places, parse_time
from .schedule import DEFAULT_WAIT_WEIGHT, Schedule, cost, format_schedule, simulate

MAX_PLACES = 10


def solve(
    trip: Trip,
    places: list[Place],
    matrix: list[list[float]] | None = None,
    require_finish_by_close: bool = False,
    wait_weight: float = DEFAULT_WAIT_WEIGHT,
) -> Schedule | None:
    """Return the best feasible Schedule, or None if no ordering works."""
    if len(places) > MAX_PLACES:
        raise ValueError(
            f"Brute force supports at most {MAX_PLACES} places "
            f"(got {len(places)}); use the OR-Tools solver instead."
        )
    if matrix is None:
        matrix = build_time_matrix(trip, places)

    best: Schedule | None = None
    best_key: tuple[float, float] | None = None

    for order in permutations(range(len(places))):
        schedule = simulate(order, trip, places, matrix, require_finish_by_close)
        if schedule is None:
            continue
        key = (cost(schedule, wait_weight), schedule.end_time)
        if best_key is None or key < best_key:
            best, best_key = schedule, key

    return best


def main() -> None:
    parser = argparse.ArgumentParser(description="Brute-force itinerary solver")
    parser.add_argument("csv", help="Path to places CSV")
    parser.add_argument("--start-name", default="Start")
    parser.add_argument("--start-lat", type=float, default=35.3071)
    parser.add_argument("--start-lon", type=float, default=-80.7352)
    parser.add_argument("--start-time", default="08:30", help="HH:MM")
    parser.add_argument(
        "--wait-weight",
        type=float,
        default=DEFAULT_WAIT_WEIGHT,
        help="Penalty per minute of waiting, relative to a minute of travel (0-1)",
    )
    parser.add_argument(
        "--finish-by-close",
        action="store_true",
        help="Require each visit to finish before closing time",
    )
    args = parser.parse_args()

    trip = Trip(
        args.start_name, args.start_lat, args.start_lon, parse_time(args.start_time)
    )
    places = load_places(args.csv)
    result = solve(
        trip,
        places,
        require_finish_by_close=args.finish_by_close,
        wait_weight=args.wait_weight,
    )

    if result is None:
        print("No feasible itinerary: the time windows can't all be satisfied.")
    else:
        print(format_schedule(result, trip))


if __name__ == "__main__":
    main()
