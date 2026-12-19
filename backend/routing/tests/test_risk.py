import unittest

from routing.risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE, Weather, assess, classify_metric


class MetricBands(unittest.TestCase):
    def test_wind_bands(self):
        cases = [(0, LOW), (24.9, LOW), (25, MODERATE), (34.9, MODERATE), (35, HIGH),
                 (44.9, HIGH), (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL), (80, NO_TRAVEL)]
        for value, level in cases:
            self.assertEqual(classify_metric("wind", value), level, value)

    def test_rain_bands_lower_inclusive_and_strict_top(self):
        cases = [(0.09, LOW), (0.10, MODERATE), (0.25, HIGH), (0.50, SEVERE),
                 (1.00, SEVERE), (1.01, NO_TRAVEL)]
        for value, level in cases:
            self.assertEqual(classify_metric("rain", value), level, value)

    def test_snow_bands(self):
        cases = [(0.4, LOW), (0.5, MODERATE), (1.0, HIGH), (2.0, SEVERE), (3.0, SEVERE), (3.01, NO_TRAVEL)]
        for value, level in cases:
            self.assertEqual(classify_metric("snow", value), level, value)


class Assessment(unittest.TestCase):
    def test_worst_metric_wins_and_is_named(self):
        r = assess(Weather(wind_mph=10, rain_in_hr=0.3, snow_in_hr=0.6), 20_000)
        self.assertEqual(r.level, HIGH)
        self.assertEqual(r.drivers, ("rain",))

    def test_wind_55_is_no_travel_for_any_load(self):
        self.assertEqual(assess(Weather(wind_mph=55), 0).level, NO_TRAVEL)

    def test_heavy_load_in_45_to_54_wind_is_no_travel(self):
        r = assess(Weather(wind_mph=48), 30_001)
        self.assertEqual(r.level, NO_TRAVEL)
        self.assertIn("30,000", r.load_rule)

    def test_load_of_exactly_30000_is_not_over_the_limit(self):
        self.assertEqual(assess(Weather(wind_mph=48), 30_000).level, SEVERE)

    def test_very_heavy_load_in_35_to_44_wind_is_severe(self):
        r = assess(Weather(wind_mph=40), 40_001)
        self.assertEqual(r.level, SEVERE)
        self.assertIn("40,000", r.load_rule)

    def test_load_of_exactly_40000_is_not_over_the_limit(self):
        self.assertEqual(assess(Weather(wind_mph=40), 40_000).level, HIGH)

    def test_light_load_in_35_to_44_wind_stays_high(self):
        self.assertEqual(assess(Weather(wind_mph=40), 10_000).level, HIGH)

    def test_load_rules_never_lower_a_level(self):
        # Heavy rain already makes this No Travel; the wind rule must not downgrade it to Severe.
        self.assertEqual(assess(Weather(wind_mph=40, rain_in_hr=1.5), 45_000).level, NO_TRAVEL)

    def test_calm_weather_is_low_for_any_load(self):
        self.assertEqual(assess(Weather(wind_mph=5), 80_000).level, LOW)


if __name__ == "__main__":
    unittest.main()
