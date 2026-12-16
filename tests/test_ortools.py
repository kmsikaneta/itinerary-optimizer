import pytest

from src import brute_force, ortools_solver
from src.benchmark import random_instance
from src.distance import build_time_matrix
from src.models import Place, Trip, load_places, parse_time
from src.schedule import cost


def sample_trip():
    return Trip("Start", 35.3071, -80.7352, parse_time("08:30"))


@pytest.mark.parametrize("w", [0.0, 0.5, 1.0])
def test_matches_brute_force_on_sample_data(w):
    trip = sample_trip()
    places = load_places("data/sample_places.csv")
    exact = brute_force.solve(trip, places, wait_weight=w)
    fast = ortools_solver.solve(trip, places, wait_weight=w, time_limit_s=1)
    assert fast is not None
    assert cost(fast, w) == pytest.approx(cost(exact, w), abs=0.1)


@pytest.mark.parametrize("n,seed", [(4, 0), (5, 1), (6, 2), (7, 3)])
def test_matches_brute_force_on_random_instances(n, seed):
    trip, places = random_instance(n, seed)
    matrix = build_time_matrix(trip, places)
    exact = brute_force.solve(trip, places, matrix)
    fast = ortools_solver.solve(trip, places, matrix, time_limit_s=1)
    assert (exact is None) == (fast is None)
    if exact:
        assert cost(fast, 0.5) <= cost(exact, 0.5) + 0.1


def test_infeasible_returns_none():
    far = Place("Far", 36.00, -80.00, 30, parse_time("09:00"), parse_time("09:05"))
    trip = Trip("Start", 35.00, -80.00, parse_time("09:00"))
    assert ortools_solver.solve(trip, [far], time_limit_s=1) is None


def test_waiting_penalty_changes_the_plan():
    trip = sample_trip()
    places = load_places("data/sample_places.csv")
    free_wait = brute_force.solve(trip, places, wait_weight=0.0)
    costly_wait = brute_force.solve(trip, places, wait_weight=0.5)
    assert free_wait.total_wait_min > costly_wait.total_wait_min


def test_finish_by_close_respected():
    p = Place("P", 35.01, -80.00, 60, parse_time("09:00"), parse_time("09:45"))
    trip = Trip("Start", 35.00, -80.00, parse_time("09:00"))
    assert ortools_solver.solve(trip, [p], time_limit_s=1) is not None
    assert ortools_solver.solve(trip, [p], require_finish_by_close=True, time_limit_s=1) is None


def test_invalid_wait_weight():
    with pytest.raises(ValueError):
        ortools_solver.solve(sample_trip(), [], wait_weight=2.0)


def test_parse_time_errors():
    with pytest.raises(ValueError):
        parse_time("9am")
    with pytest.raises(ValueError):
        parse_time("25:00")
