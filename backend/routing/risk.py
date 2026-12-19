"""Weather risk classification. Pure functions, no Django or network imports.

Boundary convention (documented in the README):
  * Every band is lower-inclusive, so 0.25 in/hr of rain is High, not Moderate.
  * Rain and snow reach No Travel only when strictly above the top threshold
    (the brief says ">1.00" and ">3.0"). Wind reaches it at >= 55 mph.
  * Load rules can only escalate a level, never lower it.
"""
from dataclasses import dataclass

LEVELS = ("low", "moderate", "high", "severe", "no_travel")
LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)

# (threshold, inclusive) for Moderate, High, Severe, No Travel.
THRESHOLDS = {
    "wind": ((25, True), (35, True), (45, True), (55, True)),
    "rain": ((0.10, True), (0.25, True), (0.50, True), (1.00, False)),
    "snow": ((0.5, True), (1.0, True), (2.0, True), (3.0, False)),
}

HEAVY_LOAD_LB = 30_000     # >30k lb: wind of 45+ mph is No Travel
VERY_HEAVY_LOAD_LB = 40_000  # >40k lb: wind of 35+ mph is at least Severe


@dataclass(frozen=True)
class Weather:
    wind_mph: float = 0.0
    rain_in_hr: float = 0.0
    snow_in_hr: float = 0.0


@dataclass(frozen=True)
class RiskResult:
    level: int
    drivers: tuple          # metrics sitting at the final level, e.g. ("wind",)
    load_rule: str | None   # human-readable load escalation, if one applied

    @property
    def name(self) -> str:
        return LEVELS[self.level]


def classify_metric(metric: str, value: float) -> int:
    """Return the risk level (0-4) for one metric on its own."""
    level = 0
    for threshold, inclusive in THRESHOLDS[metric]:
        if value >= threshold if inclusive else value > threshold:
            level += 1
        else:
            break
    return level


def assess(weather: Weather, load_lb: float) -> RiskResult:
    """Worst of wind/rain/snow, then escalate for heavy loads in wind."""
    per_metric = {
        "wind": classify_metric("wind", weather.wind_mph),
        "rain": classify_metric("rain", weather.rain_in_hr),
        "snow": classify_metric("snow", weather.snow_in_hr),
    }
    level = max(per_metric.values())
    load_rule = None
    wind = weather.wind_mph

    if wind >= 55:
        pass  # already No Travel for any load
    elif wind >= 45 and load_lb > HEAVY_LOAD_LB:
        if level < NO_TRAVEL:
            level, load_rule = NO_TRAVEL, f"Wind {wind:.0f} mph with a load over 30,000 lb"
    elif wind >= 35 and load_lb > VERY_HEAVY_LOAD_LB:
        if level < SEVERE:
            level, load_rule = SEVERE, f"Wind {wind:.0f} mph with a load over 40,000 lb"

    drivers = tuple(m for m, lv in per_metric.items() if lv == level and lv > 0)
    if load_rule and "wind" not in drivers:
        drivers += ("wind",)
    return RiskResult(level=level, drivers=drivers, load_rule=load_rule)
