import pytest

from src.brute_force import solve
from src.distance import build_time_matrix, haversine_km
from src.models import Place, Trip, parse_time
from src.schedule import simulate


def test_haversine_zero_distance():
    assert haversine_km(35.0, -80.0, 35.0, -80.0) == pytest.approx(0.0)


def test_haversine_one_degree_latitude():
    # One degree of latitude is about 111.2 km
    assert haversine_km(35.0, -80.0, 36.0, -80.0) == pytest.approx(111.2, abs=0.5)


def test_haversine_is_symmetric():
    a = haversine_km(35.2, -80.8, 35.3, -80.7)
    b = haversine_km(35.3, -80.7, 35.2, -80.8)
    assert a == pytest.approx(b)


def make_trip():
    return Trip("Start", 35.00, -80.00, parse_time("09:00"))


def test_time_window_forces_order():
    # B is closer than A, but A closes early, so A must come first.
    a = Place("A", 35.10, -80.00, 30, parse_time("09:00"), parse_time("09:30"))
    b = Place("B", 35.01, -80.00, 30, parse_time("09:00"), parse_time("18:00"))
    trip = make_trip()
    result = solve(trip, [a, b])
    assert result is not None
    assert [s.place.name for s in result.stops] == ["A", "B"]


def test_infeasible_returns_none():
    # Closes before we can possibly get there.
    far = Place("Far", 36.00, -80.00, 30, parse_time("09:00"), parse_time("09:05"))
    assert solve(make_trip(), [far]) is None


def test_waiting_for_opening():
    late = Place("Late", 35.01, -80.00, 30, parse_time("12:00"), parse_time("18:00"))
    trip = make_trip()
    result = solve(trip, [late])
    assert result is not None
    stop = result.stops[0]
    assert stop.start == parse_time("12:00")
    assert stop.wait > 0


def test_finish_by_close_is_stricter():
    # Opens fine, but a 60-minute visit can't finish before a 09:45 close.
    p = Place("P", 35.01, -80.00, 60, parse_time("09:00"), parse_time("09:45"))
    trip = make_trip()
    assert solve(trip, [p]) is not None
    assert solve(trip, [p], require_finish_by_close=True) is None


def test_too_many_places_raises():
    places = [
        Place(f"P{i}", 35.0 + i * 0.001, -80.0, 10, 0, 1439) for i in range(11)
    ]
    with pytest.raises(ValueError):
        solve(make_trip(), places)


def test_matrix_shape_and_diagonal():
    places = [Place("A", 35.1, -80.0, 10, 0, 1439), Place("B", 35.2, -80.0, 10, 0, 1439)]
    m = build_time_matrix(make_trip(), places)
    assert len(m) == 3 and all(len(row) == 3 for row in m)
    assert all(m[i][i] == 0.0 for i in range(3))
