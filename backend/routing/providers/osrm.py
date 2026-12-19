"""Routing via an OSRM-compatible Directions API.

Works with the public OSRM demo server (no key) and with Mapbox Directions
(set MAPBOX_TOKEN). Both return the same JSON shape for what we use.
"""
from dataclasses import dataclass

import requests

from ..errors import RoutingError


@dataclass
class RawRoute:
    coords: list            # [(lat, lon), ...]
    distance_m: float
    duration_s: float
    step_seconds: list | None  # per-segment durations aligned to coords, if available


class OsrmClient:
    def __init__(self, base_url="https://router.project-osrm.org", profile="driving", token=None, timeout=30, session=None):
        self.base_url = base_url.rstrip("/")
        self.profile = profile
        self.token = token
        self.timeout = timeout
        self.http = session or requests.Session()

    def routes(self, waypoints, alternatives=True):
        """waypoints: [(lat, lon), ...]. Returns a list of RawRoute (best first)."""
        coord_str = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in waypoints)
        params = {
            "overview": "full",
            "geometries": "geojson",
            "annotations": "duration",
            "steps": "false",
        }
        if alternatives:
            # Mapbox only accepts true/false; OSRM accepts a count.
            params["alternatives"] = "true" if self.token else "3"
        if self.token:
            params["access_token"] = self.token
        url = f"{self.base_url}/route/v1/{self.profile}/{coord_str}"
        try:
            resp = self.http.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            raise RoutingError(f"Routing service is unreachable: {exc}") from exc
        if resp.status_code != 200:
            raise RoutingError(f"Routing service returned HTTP {resp.status_code}.")
        data = resp.json()
        if data.get("code") != "Ok":
            msg = data.get("message") or data.get("code") or "unknown error"
            raise RoutingError(f"No route found: {msg}")
        return [self._parse(r) for r in data["routes"]]

    @staticmethod
    def _parse(route):
        coords = [(lat, lon) for lon, lat in route["geometry"]["coordinates"]]
        steps = []
        for leg in route.get("legs", []):
            steps.extend((leg.get("annotation") or {}).get("duration") or [])
        return RawRoute(
            coords=coords,
            distance_m=route["distance"],
            duration_s=route["duration"],
            step_seconds=steps if len(steps) == len(coords) - 1 else None,
        )
