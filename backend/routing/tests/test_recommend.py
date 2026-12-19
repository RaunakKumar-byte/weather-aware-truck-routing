import unittest

from routing.recommend import recommend, summarize


def make(route_id, stretches, minutes, miles=100):
    return summarize(route_id, stretches, minutes, miles)


class Ranking(unittest.TestCase):
    def test_fewest_severe_miles_beats_speed(self):
        fast_but_severe = make("a", [(50, 3), (50, 0)], 100)
        slow_and_safe = make("b", [(100, 2)], 300)
        ordered, info = recommend([fast_but_severe, slow_and_safe])
        self.assertEqual(info["route_id"], "b")
        self.assertIn("Severe", info["reasons"][0])

    def test_high_miles_break_a_severe_tie(self):
        a = make("a", [(60, 2), (40, 0)], 100)
        b = make("b", [(20, 2), (80, 1)], 200)
        self.assertEqual(recommend([a, b])[1]["route_id"], "b")

    def test_average_risk_breaks_a_high_tie(self):
        a = make("a", [(100, 1)], 100)
        b = make("b", [(100, 0)], 300)
        self.assertEqual(recommend([a, b])[1]["route_id"], "b")

    def test_travel_time_is_the_last_tiebreaker(self):
        a = make("a", [(100, 1)], 200)
        b = make("b", [(100, 1)], 150)
        self.assertEqual(recommend([a, b])[1]["route_id"], "b")

    def test_no_travel_is_worse_than_severe(self):
        blocked = make("a", [(10, 4), (90, 0)], 100)
        severe = make("b", [(40, 3), (60, 0)], 100)
        self.assertEqual(recommend([blocked, severe])[1]["route_id"], "b")

    def test_flags_when_every_route_is_blocked(self):
        a = make("a", [(10, 4), (90, 0)], 100)
        b = make("b", [(20, 4), (80, 0)], 100)
        _, info = recommend([a, b])
        self.assertTrue(info["all_blocked"])

    def test_sub_mile_differences_do_not_decide(self):
        a = make("a", [(0.3, 3), (99.7, 0)], 200)
        b = make("b", [(100, 0)], 100)
        # 0.3 severe miles rounds to 0, so the faster route wins on later criteria.
        self.assertEqual(recommend([a, b])[1]["route_id"], "b")

    def test_average_is_weighted_by_miles(self):
        s = make("a", [(90, 0), (10, 4)], 100)
        self.assertAlmostEqual(s.avg_score, 0.4)


if __name__ == "__main__":
    unittest.main()
