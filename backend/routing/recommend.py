"""Route summaries and the recommendation ranking. Pure functions."""
import math
from dataclasses import dataclass

from .risk import HIGH, LEVELS, NO_TRAVEL, SEVERE


def round_half_up(x, places=0):
    f = 10 ** places
    return math.floor(x * f + 0.5) / f


@dataclass(frozen=True)
class RouteSummary:
    route_id: str
    miles_by_level: dict     # level name -> miles
    avg_score: float         # mile-weighted mean of level index (0-4)
    worst_level: int
    duration_min: float
    distance_mi: float

    @property
    def no_travel_miles(self):
        return self.miles_by_level["no_travel"]

    @property
    def severe_miles(self):
        return self.miles_by_level["severe"]

    @property
    def high_miles(self):
        return self.miles_by_level["high"]


def summarize(route_id, stretches, duration_min, distance_mi):
    """stretches: iterable of (miles, level_index) covering the whole route."""
    miles = {name: 0.0 for name in LEVELS}
    weighted, total, worst = 0.0, 0.0, 0
    for mi, level in stretches:
        miles[LEVELS[level]] += mi
        weighted += mi * level
        total += mi
        worst = max(worst, level)
    avg = weighted / total if total else 0.0
    return RouteSummary(route_id, miles, avg, worst, duration_min, distance_mi)


# Priority order. "No Travel miles" is an addition to the brief's list: a route
# that crosses No Travel weather must never beat one that does not.
CRITERIA = (
    ("no_travel_miles", "fewest No Travel miles", lambda s: round_half_up(s.no_travel_miles)),
    ("severe_miles", "fewest Severe miles", lambda s: round_half_up(s.severe_miles)),
    ("high_miles", "fewest High miles", lambda s: round_half_up(s.high_miles)),
    ("avg_risk", "lowest average risk", lambda s: round_half_up(s.avg_score, 2)),
    ("duration", "shortest travel time", lambda s: round_half_up(s.duration_min)),
)


def sort_key(summary):
    return tuple(fn(summary) for _, _, fn in CRITERIA)


def rank(summaries):
    return sorted(summaries, key=sort_key)


def _fmt(key, value):
    if key == "avg_risk":
        return f"{value:.2f}"
    if key == "duration":
        h, m = divmod(int(value), 60)
        return f"{h}h {m:02d}m"
    return f"{value:g} mi"


def recommend(summaries):
    """Return (ordered summaries, explanation dict)."""
    ordered = rank(summaries)
    best = ordered[0]
    explanation = {
        "route_id": best.route_id,
        "all_blocked": best.no_travel_miles > 0.5 and all(s.no_travel_miles > 0.5 for s in ordered),
        "reasons": [],
    }
    if len(ordered) == 1:
        explanation["reasons"].append("Only one route was available.")
    else:
        best_key = sort_key(best)
        runner_key = sort_key(ordered[1])
        decisive = next((i for i in range(len(CRITERIA)) if best_key[i] != runner_key[i]), None)
        if decisive is None:
            explanation["reasons"].append("All routes have the same risk and travel time; the first was picked.")
        else:
            key, label, fn = CRITERIA[decisive]
            others = ", ".join(_fmt(key, fn(s)) for s in ordered[1:])
            explanation["reasons"].append(f"Decided by {label}: {_fmt(key, fn(best))} vs {others}.")
            if decisive > 0:
                tied = ", ".join(CRITERIA[i][1] for i in range(decisive))
                explanation["reasons"].append(f"Tied with the runner-up on {tied}.")
    if explanation["all_blocked"]:
        explanation["reasons"].append(
            "Every route crosses No Travel weather at this departure time. Consider leaving at a different time."
        )
    return ordered, explanation
