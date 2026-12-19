import unittest

from routing import geometry as geo


class Geometry(unittest.TestCase):
    def setUp(self):
        # Roughly 69 miles per degree of latitude along a meridian.
        self.coords = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)]
        self.cum = geo.cumulative_miles(self.coords)

    def test_distance(self):
        self.assertAlmostEqual(self.cum[-1], 138.0, delta=0.5)

    def test_checkpoint_marks_include_start_and_destination(self):
        self.assertEqual(geo.checkpoint_miles(60, 25), [0.0, 25.0, 50.0, 60])
        self.assertEqual(geo.checkpoint_miles(50, 25), [0.0, 25.0, 50])

    def test_coverage_ranges_tile_the_route_without_gaps(self):
        marks = geo.checkpoint_miles(60, 25)
        ranges = geo.coverage_ranges(marks)
        self.assertEqual(ranges[0][0], 0)
        self.assertEqual(ranges[-1][1], 60)
        for (_, hi), (lo, _) in zip(ranges, ranges[1:]):
            self.assertAlmostEqual(hi, lo)
        self.assertAlmostEqual(sum(hi - lo for lo, hi in ranges), 60)

    def test_eta_uses_router_step_durations(self):
        # First half is slow (60 min), second half fast (30 min).
        minutes = geo.cumulative_minutes(self.cum, 90, step_seconds=[3600, 1800])
        self.assertAlmostEqual(geo.value_at(self.cum, minutes, self.cum[1]), 60, delta=0.01)
        self.assertAlmostEqual(geo.value_at(self.cum, minutes, self.cum[-1]), 90, delta=0.01)

    def test_eta_falls_back_to_even_spread(self):
        minutes = geo.cumulative_minutes(self.cum, 120, step_seconds=None)
        self.assertAlmostEqual(geo.value_at(self.cum, minutes, self.cum[-1] / 2), 60, delta=0.5)

    def test_point_at_midpoint(self):
        lat, lon = geo.point_at(self.coords, self.cum, self.cum[-1] / 2)
        self.assertAlmostEqual(lat, 1.0, delta=0.01)

    def test_slice_keeps_requested_range(self):
        piece = geo.slice_coords(self.coords, self.cum, 30, 100)
        self.assertAlmostEqual(geo.cumulative_miles(piece)[-1], 70, delta=0.5)

    def test_simplify_drops_collinear_points_and_keeps_ends(self):
        line = [(0, 0), (0.5, 0.0), (1, 0), (1.5, 0.0), (2, 0)]
        self.assertEqual(geo.simplify(line, 0.001), [(0, 0), (2, 0)])


if __name__ == "__main__":
    unittest.main()
