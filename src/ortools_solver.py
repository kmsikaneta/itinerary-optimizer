"""Optimized solver using Google OR-Tools' routing library.

Same problem as brute_force.py, but it scales to dozens of places.

How the problem is modeled
--------------------------
* One "vehicle" (you), starting at node 0 (the trip start).
* Every place is a node that MUST be visited.
* A "Time" dimension tracks the clock. At each place the clock value is the
  time the visit STARTS, and it must lie inside [open, close].
  Arriving early is allowed: the difference is "slack" (waiting).
* The route is open-ended: you don't have to return to the start, so
  every arc back to node 0 costs nothing.

Objective
---------
We want   travel + w * wait.

OR-Tools' "span" of the time dimension is  travel + wait + total_visit_time.
Total visit time is the same for every route (all places get visited), so

    travel + w*wait  =  (1 - w)*travel + w*span  -  constant

which we express as an arc cost of (1-w)*travel plus a span coefficient w.
OR-Tools needs integers, so everything is scaled to seconds and the
weights to whole percentages.
"""
from __future__ import annotations

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from .distance import build_time_matrix
from .models import Place, Trip
from .schedule import DEFAULT_WAIT_WEIGHT, Schedule, simulate

SECONDS = 60          # minutes -> seconds
DAY = 24 * 60 * SECONDS


def solve(
    trip: Trip,
    places: list[Place],
    matrix: list[list[float]] | None = None,
    require_finish_by_close: bool = False,
    wait_weight: float = DEFAULT_WAIT_WEIGHT,
    time_limit_s: int = 2,
    metaheuristic: bool = True,
) -> Schedule | None:
    """Return a good feasible Schedule, or None if none was found.

    metaheuristic=True  -> Guided Local Search: slower (uses the whole time
                           limit) but usually finds the optimum.
    metaheuristic=False -> first solution + basic local search: very fast,
                           occasionally a bit worse.
    """
    if not 0.0 <= wait_weight <= 1.0:
        raise ValueError("wait_weight must be between 0 and 1")
    n = len(places)
    if n == 0:
        return Schedule([], 0.0, 0.0, float(trip.start_time_min))
    if matrix is None:
        matrix = build_time_matrix(trip, places)

    # Integer seconds. Index 0 = start, 1..n = places.
    travel = [[int(round(matrix[i][j] * SECONDS)) for j in range(n + 1)] for i in range(n + 1)]
    service = [0] + [p.duration_min * SECONDS for p in places]

    manager = pywrapcp.RoutingIndexManager(n + 1, 1, 0)
    routing = pywrapcp.RoutingModel(manager)

    w_pct = int(round(wait_weight * 100))

    def time_cb(from_index: int, to_index: int) -> int:
        i, j = manager.IndexToNode(from_index), manager.IndexToNode(to_index)
        # Time spent = visit at i + travel i -> j (nothing to travel when the route ends).
        return service[i] + (0 if j == 0 else travel[i][j])

    def cost_cb(from_index: int, to_index: int) -> int:
        i, j = manager.IndexToNode(from_index), manager.IndexToNode(to_index)
        return 0 if j == 0 else (100 - w_pct) * travel[i][j]

    time_idx = routing.RegisterTransitCallback(time_cb)
    cost_idx = routing.RegisterTransitCallback(cost_cb)
    routing.SetArcCostEvaluatorOfAllVehicles(cost_idx)

    routing.AddDimension(time_idx, DAY, 2 * DAY, False, "Time")
    time_dim = routing.GetDimensionOrDie("Time")
    time_dim.SetGlobalSpanCostCoefficient(w_pct)

    # Start the clock at the trip's start time.
    start_var = time_dim.CumulVar(routing.Start(0))
    start_var.SetRange(trip.start_time_min * SECONDS, trip.start_time_min * SECONDS)

    # Time windows for every place.
    for k, place in enumerate(places, start=1):
        latest = place.close_min * SECONDS
        if require_finish_by_close:
            latest -= place.duration_min * SECONDS
        earliest = place.open_min * SECONDS
        if latest < earliest:
            return None  # window too short for the visit
        time_dim.CumulVar(manager.NodeToIndex(k)).SetRange(earliest, latest)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    if metaheuristic:
        params.local_search_metaheuristic = (
            routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
        )
    params.time_limit.FromSeconds(time_limit_s)

    solution = routing.SolveWithParameters(params)
    if solution is None:
        return None

    # Read the visiting order, then re-simulate it with the shared simulator
    # so the schedule is computed identically to the brute-force solver.
    order: list[int] = []
    index = routing.Start(0)
    while not routing.IsEnd(index):
        node = manager.IndexToNode(index)
        if node != 0:
            order.append(node - 1)
        index = solution.Value(routing.NextVar(index))

    return simulate(tuple(order), trip, places, matrix, require_finish_by_close)
