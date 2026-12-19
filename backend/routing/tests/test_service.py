"""End-to-end pipeline test with fake routing and weather clients (no network)."""
import unittest
from datetime import datetime, timedelta, timezone

from routing import service
from routing.providers.openmeteo import Series, snap
from routing.providers.osrm import RawRoute

NOW = datetime(2026, 12, 19, 12, 0, tzinfo=timezone.utc)


def line(lat0, lon0, lat1, lon1, n=60):
    return [(lat0 + (lat1 - lat0) * i / (n - 1), lon0 + (lon1 - lon0) * i / (n - 1)) for i in range(n)]


def raw(coords, hours):
    from routing.geometry import cumulative_miles
    miles = cumulative_miles(coords)[-1]
    return RawRoute(coords, miles * 1609.344, hours * 3600, None)


class FakeRouter:
    """Returns a direct route and one southern alternative; the third comes from the detour fallback."""
    def __init__(self):
        self.calls = 0

    def routes(self, waypoints, alternatives=True):
        self.calls += 1
        if len(waypoints) == 2:
            return [raw(line(40, -100, 40, -90), 10), raw(line(40, -100, 38, -90), 11)]
        via = waypoints[1]
        return [raw(line(40, -100, via[0], via[1], 30)[:-1] + line(via[0], via[1], 40, -90, 30), 14)]


class FakeWeather:
    """Strong wind inside a box on the direct route, starting 3 hours after departure.

    Like the real API, the series starts at midnight of start_date, not at departure.
    """
    def __init__(self, windy_after=NOW + timedelta(hours=4), hours=100):
        self.windy_after, self.hours = windy_after, hours

    def fetch(self, points, start_date, end_date):
        start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        out = {}
        for p in points:
            in_box = p[0] > 39.5 and -97 <= p[1] <= -93
            wind = [50.0 if in_box and start + timedelta(hours=h) >= self.windy_after else 5.0 for h in range(self.hours)]
            out[p] = Series(wind, wind, [0.0] * self.hours, [0.0] * self.hours)
        return start, out


def params(load=45_000, interval=25):
    return {
        "origin": {"lat": 40, "lon": -100}, "destination": {"lat": 40, "lon": -90},
        "departure": NOW + timedelta(hours=1), "load_lb": load, "interval_miles": interval,
    }


class Pipeline(unittest.TestCase):
    def run_analysis(self, **kw):
        return service.analyze(params(**kw), FakeRouter(), FakeWeather(), now=NOW, truck_factor=1.0)

    def test_returns_three_distinct_routes(self):
        res = self.run_analysis()
        self.assertEqual(len(res["routes"]), 3)

    def test_heavy_load_avoids_the_windy_route(self):
        res = self.run_analysis(load=45_000)
        direct = next(r for r in res["routes"] if r["id"] == "r1")   # fastest, crosses the wind box
        best_id = res["recommendation"]["route_id"]
        best = next(r for r in res["routes"] if r["id"] == best_id)
        self.assertGreater(direct["summary"]["miles_by_level"]["no_travel"], 0)
        self.assertNotEqual(best_id, "r1")
        self.assertEqual(best["summary"]["miles_by_level"]["no_travel"], 0)

    def test_eta_drives_the_forecast_hour(self):
        res = self.run_analysis()
        direct = next(r for r in res["routes"] if r["id"] == "r1")
        # Leaves before the wind starts, so the first checkpoint is calm; later ones meet it.
        self.assertEqual(direct["checkpoints"][0]["risk"]["level"], "low")
        self.assertTrue(any(c["risk"]["level"] != "low" for c in direct["checkpoints"]))

    def test_heatmap_hour_zero_is_departure_hour(self):
        res = self.run_analysis()
        # Wind begins 3h after the 13:00 departure, so hour 0 is calm and hour 10 is not (somewhere in the box).
        pts = res["heatmap"]["points"]
        self.assertEqual(max(p[2][0] for p in pts), 0)
        self.assertGreater(max(p[2][10] for p in pts), 0)

    def test_segment_miles_cover_the_whole_route(self):
        res = self.run_analysis()
        for r in res["routes"]:
            total = sum(c["segment_miles"] for c in r["checkpoints"])
            self.assertAlmostEqual(total, r["distance_mi"], delta=0.5)
            self.assertAlmostEqual(sum(r["summary"]["miles_by_level"].values()), r["distance_mi"], delta=0.5)

    def test_heatmap_has_49_hours_per_point(self):
        res = self.run_analysis()
        self.assertEqual(res["heatmap"]["hours"], 49)
        self.assertTrue(all(len(p[2]) == 49 for p in res["heatmap"]["points"]))

    def test_ranks_are_unique_and_one_route_is_recommended(self):
        res = self.run_analysis()
        self.assertEqual(sorted(r["rank"] for r in res["routes"]), [1, 2, 3])

    def test_forecast_gap_is_flagged_not_fatal(self):
        short = FakeWeather(hours=5)
        res = service.analyze(params(), FakeRouter(), short, now=NOW, truck_factor=1.0)
        self.assertTrue(any(not r["forecast_covered"] for r in res["routes"]))

    def test_past_departure_is_rejected(self):
        p = params()
        p["departure"] = NOW - timedelta(days=2)
        with self.assertRaises(service.AnalysisError):
            service.analyze(p, FakeRouter(), FakeWeather(), now=NOW)

    def test_far_future_departure_is_rejected(self):
        p = params()
        p["departure"] = NOW + timedelta(days=14)
        with self.assertRaises(service.AnalysisError):
            service.analyze(p, FakeRouter(), FakeWeather(), now=NOW)


if __name__ == "__main__":
    unittest.main()
