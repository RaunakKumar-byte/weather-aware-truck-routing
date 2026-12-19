"""Geometry helpers: distances, sampling along a polyline, ETAs, simplification."""
import bisect
import math

EARTH_RADIUS_MI = 3958.7613


def haversine_mi(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(math.sqrt(h))


def cumulative_miles(coords):
    cum = [0.0]
    for i in range(1, len(coords)):
        cum.append(cum[-1] + haversine_mi(coords[i - 1], coords[i]))
    return cum


def cumulative_minutes(cum_miles, total_minutes, step_seconds=None):
    """Cumulative driving minutes at each vertex.

    Uses the router's per-segment durations when they line up with the geometry
    (so slow urban stretches and fast highway stretches are respected), and
    falls back to spreading total time evenly by distance otherwise.
    """
    if step_seconds and len(step_seconds) == len(cum_miles) - 1:
        raw = [0.0]
        for s in step_seconds:
            raw.append(raw[-1] + s / 60.0)
        scale = total_minutes / raw[-1] if raw[-1] > 0 else 1.0
        return [m * scale for m in raw]
    total_mi = cum_miles[-1] or 1.0
    return [total_minutes * d / total_mi for d in cum_miles]


def _lerp_index(cum, target):
    """Return (i, frac) such that target lies between cum[i] and cum[i+1]."""
    target = min(max(target, 0.0), cum[-1])
    i = min(bisect.bisect_right(cum, target) - 1, len(cum) - 2)
    i = max(i, 0)
    span = cum[i + 1] - cum[i]
    return i, ((target - cum[i]) / span if span > 0 else 0.0)


def point_at(coords, cum_miles, mile):
    i, f = _lerp_index(cum_miles, mile)
    a, b = coords[i], coords[i + 1]
    return (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)


def value_at(cum_miles, series, mile):
    """Interpolate any per-vertex series (e.g. cumulative minutes) at a mile mark."""
    i, f = _lerp_index(cum_miles, mile)
    return series[i] + (series[i + 1] - series[i]) * f


def slice_coords(coords, cum_miles, start_mile, end_mile):
    """Sub-polyline between two mile marks, including interpolated end points."""
    out = [point_at(coords, cum_miles, start_mile)]
    lo = bisect.bisect_right(cum_miles, start_mile)
    hi = bisect.bisect_left(cum_miles, end_mile)
    out.extend(coords[lo:hi])
    out.append(point_at(coords, cum_miles, end_mile))
    return out


def checkpoint_miles(total_miles, interval):
    """Checkpoints at 0, I, 2I ... plus the destination."""
    marks = [0.0]
    m = interval
    while m < total_miles - 1e-6:
        marks.append(float(m))
        m += interval
    if total_miles > 0:
        marks.append(total_miles)
    return marks


def coverage_ranges(marks):
    """Stretch of road each checkpoint speaks for: halfway to its neighbours."""
    ranges = []
    for i, m in enumerate(marks):
        lo = marks[0] if i == 0 else (marks[i - 1] + m) / 2
        hi = marks[-1] if i == len(marks) - 1 else (m + marks[i + 1]) / 2
        ranges.append((lo, hi))
    return ranges


def simplify(coords, tolerance_deg=0.0008):
    """Iterative Ramer-Douglas-Peucker. Endpoints are always kept."""
    n = len(coords)
    if n < 3:
        return list(coords)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        (y1, x1), (y2, x2) = coords[s], coords[e]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        best, idx = 0.0, -1
        for i in range(s + 1, e):
            y, x = coords[i]
            if norm == 0:
                d = math.hypot(x - x1, y - y1)
            else:
                d = abs(dy * (x - x1) - dx * (y - y1)) / norm
            if d > best:
                best, idx = d, i
        if best > tolerance_deg and idx != -1:
            keep[idx] = True
            stack.append((s, idx))
            stack.append((idx, e))
    return [c for c, k in zip(coords, keep) if k]
