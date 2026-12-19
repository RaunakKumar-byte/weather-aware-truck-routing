"""One full analysis: routes -> checkpoints -> weather -> risk -> recommendation -> heatmap.

Routing and weather clients are injected, so this module is tested offline with fakes.
"""
import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from . import geometry as geo
from . import recommend as rec
from . import risk
from .errors import AnalysisError, RoutingError, WeatherError
from .providers.openmeteo import snap

METERS_PER_MILE = 1609.344
HEAT_HOURS = 48                  # slider covers hour 0..48 after departure
MAX_HEAT_POINTS_PER_ROUTE = 90
MAX_WEATHER_POINTS = 450         # keeps us inside free-tier rate limits
FORECAST_LIMIT_DAYS = 15         # Open-Meteo serves today + 15 days
WANTED_ROUTES = 3


# --------------------------------------------------------------------------- routes
@dataclass
class RouteGeo:
    coords: list
    cum_mi: list
    cum_min: list
    total_mi: float
    total_min: float


def _cells(coords, step=0.03):
    stride = max(1, len(coords) // 400)
    return {(round(lat / step), round(lon / step)) for lat, lon in coords[::stride]}


def _overlap(coords, cells, step=0.03):
    stride = max(1, len(coords) // 200)
    sample = coords[::stride]
    hits = 0
    for lat, lon in sample:
        cx, cy = round(lat / step), round(lon / step)
        if any((cx + dx, cy + dy) in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
            hits += 1
    return hits / len(sample)


def _offset(point, bearing, miles):
    lat1, lon1 = math.radians(point[0]), math.radians(point[1])
    d = miles / geo.EARTH_RADIUS_MI
    lat2 = math.asin(math.sin(lat1) * math.cos(d) + math.cos(lat1) * math.sin(d) * math.cos(bearing))
    lon2 = lon1 + math.atan2(math.sin(bearing) * math.sin(d) * math.cos(lat1), math.cos(d) - math.sin(lat1) * math.sin(lat2))
    return (math.degrees(lat2), math.degrees(lon2))


def _bearing(a, b):
    lat1, lat2, dlon = math.radians(a[0]), math.radians(b[0]), math.radians(b[1] - a[1])
    y = math.sin(dlon) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return math.atan2(y, x)


def _detour_waypoints(base_coords):
    """Via points on either side of the main route, used when the router offers too few alternatives."""
    cum = geo.cumulative_miles(base_coords)
    total = cum[-1]
    offset = min(max(total * 0.12, 10), 90)
    for frac in (0.5, 0.33, 0.66):
        here = geo.point_at(base_coords, cum, total * frac)
        ahead = geo.point_at(base_coords, cum, min(total * (frac + 0.05), total))
        behind = geo.point_at(base_coords, cum, max(total * (frac - 0.05), 0))
        heading = _bearing(behind, ahead)
        for side in (1, -1):
            yield _offset(here, heading + side * math.pi / 2, offset)


def get_route_options(router, origin, destination, wanted=WANTED_ROUTES):
    """Up to `wanted` clearly different routes, fastest first."""
    candidates = router.routes([origin, destination], alternatives=True)
    unique, seen = [], []

    def add(route):
        coords = route.coords
        if len(coords) < 2:
            return False
        if any(_overlap(coords, c) > 0.9 for c in seen):
            return False
        unique.append(route)
        seen.append(_cells(coords))
        return True

    for r in candidates:
        if len(unique) < wanted:
            add(r)

    if unique and len(unique) < wanted:
        base = unique[0]
        for via in _detour_waypoints(base.coords):
            if len(unique) >= wanted:
                break
            try:
                extra = router.routes([origin, via, destination], alternatives=False)[0]
            except RoutingError:
                continue
            if extra.distance_m <= base.distance_m * 1.8:
                add(extra)

    if not unique:
        raise RoutingError("The routing service returned no usable route.")
    unique.sort(key=lambda r: r.duration_s)
    return unique


def _build_geo(raw, truck_factor):
    cum_mi = geo.cumulative_miles(raw.coords)
    total_min = raw.duration_s / 60.0 * truck_factor
    cum_min = geo.cumulative_minutes(cum_mi, total_min, raw.step_seconds)
    return RouteGeo(raw.coords, cum_mi, cum_min, cum_mi[-1], total_min)


# --------------------------------------------------------------------------- analysis
def _iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _validate_departure(departure, now):
    if departure < now - timedelta(hours=6):
        raise AnalysisError("Departure time is in the past. Pick a time from now onward.")
    if departure > now + timedelta(days=FORECAST_LIMIT_DAYS - 3):
        raise AnalysisError("Forecasts only reach about two weeks ahead. Pick an earlier departure.")


def _plan_checkpoints(geos, interval):
    """Pick checkpoint miles for every route, widening the interval if it would need too many forecasts."""
    used = float(interval)
    while True:
        plans, points = [], set()
        for g in geos:
            marks = geo.checkpoint_miles(g.total_mi, used)
            coords = [geo.point_at(g.coords, g.cum_mi, m) for m in marks]
            plans.append((marks, coords))
            points.update(snap(*c) for c in coords)
        if len(points) <= MAX_WEATHER_POINTS or used >= 200:
            return used, plans, points
        used = math.ceil(used * 1.5)


def analyze(params, router, weather, now=None, truck_factor=1.15, wind_metric="sustained"):
    now = now or datetime.now(timezone.utc)
    departure = params["departure"].astimezone(timezone.utc)
    load = params["load_lb"]
    origin = (params["origin"]["lat"], params["origin"]["lon"])
    destination = (params["destination"]["lat"], params["destination"]["lon"])
    _validate_departure(departure, now)

    raw_routes = get_route_options(router, origin, destination)
    geos = [_build_geo(r, truck_factor) for r in raw_routes]
    if geos[0].total_mi < 0.5:
        raise AnalysisError("Origin and destination are too close together to route.")

    interval_used, plans, needed_points = _plan_checkpoints(geos, params["interval_miles"])

    t0 = departure.replace(minute=0, second=0, microsecond=0)
    latest_arrival = max(departure + timedelta(minutes=g.total_min) for g in geos)
    horizon = max(t0 + timedelta(hours=HEAT_HOURS), latest_arrival) + timedelta(hours=1)
    last_day = (now + timedelta(days=FORECAST_LIMIT_DAYS)).date()
    end_date = min(horizon.date(), last_day).isoformat()
    series_start, forecast = weather.fetch(needed_points, t0.date().isoformat(), end_date)
    # The series begins at midnight of the first date, not at departure, so heat hour 0 sits at this offset.
    heat_offset = round((t0 - series_start).total_seconds() / 3600)

    def series_for(lat, lon):
        try:
            return forecast[snap(lat, lon)]
        except KeyError as exc:
            raise WeatherError("Forecast data was missing for part of the route.") from exc

    def wind_of(s, i):
        return (s.gust if wind_metric == "gust" else s.wind)[i]

    def weather_at(s, i):
        return risk.Weather(wind_mph=wind_of(s, i), rain_in_hr=s.rain[i], snow_in_hr=s.snow[i])

    routes_out, summaries = [], []
    heat_candidates = []
    for idx, (g, (marks, coords)) in enumerate(zip(geos, plans)):
        route_id = f"r{idx + 1}"
        ranges = geo.coverage_ranges(marks)
        checkpoints, stretches, segments = [], [], []
        covered_all = True
        for mile, (lat, lon), (lo, hi) in zip(marks, coords, ranges):
            minutes = geo.value_at(g.cum_mi, g.cum_min, mile)
            eta = departure + timedelta(minutes=minutes)
            s = series_for(lat, lon)
            hour = round((eta - series_start).total_seconds() / 3600)
            covered = 0 <= hour < len(s.wind)
            covered_all &= covered
            hour = min(max(hour, 0), len(s.wind) - 1)
            result = risk.assess(weather_at(s, hour), load)
            seg_mi = hi - lo
            stretches.append((seg_mi, result.level))
            checkpoints.append({
                "mile": round(mile, 1),
                "lat": round(lat, 5), "lon": round(lon, 5),
                "eta": _iso(eta),
                "segment_miles": round(seg_mi, 1),
                "forecast_covered": covered,
                "weather": {
                    "wind_mph": round(s.wind[hour], 1), "gust_mph": round(s.gust[hour], 1),
                    "rain_in_hr": round(s.rain[hour], 2), "snow_in_hr": round(s.snow[hour], 2),
                },
                "risk": {"level": result.name, "score": result.level, "drivers": list(result.drivers), "load_rule": result.load_rule},
            })
            piece = [[round(a, 5), round(b, 5)] for a, b in geo.simplify(geo.slice_coords(g.coords, g.cum_mi, lo, hi), 0.0004)]
            if segments and segments[-1]["score"] == result.level:
                segments[-1]["coords"].extend(piece[1:])
            else:
                segments.append({"level": result.name, "score": result.level, "coords": piece})

        summary = rec.summarize(route_id, stretches, g.total_min, g.total_mi)
        summaries.append(summary)
        stride = max(1, math.ceil(len(coords) / MAX_HEAT_POINTS_PER_ROUTE))
        heat_candidates.extend(coords[::stride] + ([coords[-1]] if (len(coords) - 1) % stride else []))
        routes_out.append({
            "id": route_id,
            "label": "ABC"[idx],
            "distance_mi": round(g.total_mi, 1),
            "duration_min": round(g.total_min),
            "departure": _iso(departure),
            "arrival": _iso(departure + timedelta(minutes=g.total_min)),
            "forecast_covered": covered_all,
            "summary": {
                "miles_by_level": {k: round(v, 1) for k, v in summary.miles_by_level.items()},
                "avg_risk": round(summary.avg_score, 2),
                "worst_level": risk.LEVELS[summary.worst_level],
            },
            "checkpoints": checkpoints,
            "segments": segments,
            "tags": [],
        })

    fastest = min(routes_out, key=lambda r: r["duration_min"])
    shortest = min(routes_out, key=lambda r: r["distance_mi"])
    fastest["tags"].append("Fastest")
    if shortest is not fastest:
        shortest["tags"].append("Shortest")
    else:
        fastest["tags"].append("Shortest")

    ordered, recommendation = rec.recommend(summaries)
    recommendation["ranking"] = [s.route_id for s in ordered]
    for pos, s in enumerate(ordered, start=1):
        r = next(x for x in routes_out if x["id"] == s.route_id)
        r["rank"] = pos

    return {
        "routes": routes_out,
        "recommendation": recommendation,
        "heatmap": _heatmap(heat_candidates, series_for, weather_at, load, t0, heat_offset),
        "meta": {
            "interval_requested": params["interval_miles"],
            "interval_used": interval_used,
            "load_lb": load,
            "wind_metric": wind_metric,
            "truck_time_factor": truck_factor,
            "forecast_start": _iso(t0),
            "warnings": (
                [f"Checkpoint spacing widened from {params['interval_miles']} to {interval_used} miles to stay within forecast limits."]
                if interval_used != params["interval_miles"] else []
            ),
        },
    }


def _heatmap(candidates, series_for, weather_at, load, t0, offset):
    """Risk score for every corridor point and every hour 0..48, so the slider needs no network calls."""
    points, seen = [], set()
    for lat, lon in candidates:
        key = snap(lat, lon)
        if key in seen:
            continue
        seen.add(key)
        s = series_for(lat, lon)
        last = len(s.wind) - 1
        scores = [risk.assess(weather_at(s, min(offset + h, last)), load).level for h in range(HEAT_HOURS + 1)]
        points.append([round(lat, 4), round(lon, 4), scores])
    return {"start": _iso(t0), "hours": HEAT_HOURS + 1, "points": points}
