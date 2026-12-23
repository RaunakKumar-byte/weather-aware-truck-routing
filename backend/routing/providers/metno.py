"""Fallback forecast from MET Norway (free, no key, needs an identifying User-Agent).

Used when Open-Meteo rate-limits this server. Differences from Open-Meteo:
  * the compact feed has no wind gusts, so gusts equal sustained wind;
  * it has no snowfall amount, so precipitation is treated as snow when the
    symbol says snow or the air is at or below 0 C, at 10 mm of snow per 1 mm of water;
  * it is hourly for about 2.5 days and 6-hourly after that, so 6-hour totals are
    spread evenly over their hours.
"""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests

from ..errors import WeatherError
from .openmeteo import Series

URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
MS_TO_MPH = 2.23694
MM_TO_INCH = 1 / 25.4
SNOW_RATIO = 10
RETRY_DELAYS = (1, 3, 8)


def parse_timeseries(payload, start, hours):
    """Turn one MET Norway response into an hourly Series beginning at `start`."""
    entries = []
    for item in payload["properties"]["timeseries"]:
        when = datetime.fromisoformat(item["time"].replace("Z", "+00:00"))
        data = item["data"]
        details = data["instant"]["details"]
        one, six = data.get("next_1_hours"), data.get("next_6_hours")
        if one:
            mm, symbol = one["details"].get("precipitation_amount", 0.0), one["summary"]["symbol_code"]
        elif six:
            mm, symbol = six["details"].get("precipitation_amount", 0.0) / 6, six["summary"]["symbol_code"]
        else:
            mm, symbol = 0.0, ""
        entries.append((when, details.get("wind_speed", 0.0) * MS_TO_MPH, details.get("air_temperature", 5.0), mm, symbol))
    if not entries:
        raise WeatherError("The backup weather service returned no forecast.")
    entries.sort(key=lambda e: e[0])

    wind, rain, snow = [], [], []
    j = 0
    for h in range(hours):
        moment = start + timedelta(hours=h)
        while j + 1 < len(entries) and entries[j + 1][0] <= moment:
            j += 1
        _, mph, temp, mm, symbol = entries[j]
        is_snow = "snow" in symbol or (mm > 0 and temp <= 0)
        wind.append(mph)
        rain.append(0.0 if is_snow else mm * MM_TO_INCH)
        snow.append(mm * SNOW_RATIO * MM_TO_INCH if is_snow else 0.0)
    return Series(wind, list(wind), rain, snow)


class MetNoClient:
    name = "met-norway"

    def __init__(self, user_agent, cache=None, session=None, timeout=20, cache_seconds=1800, retry_delays=RETRY_DELAYS):
        self.user_agent = user_agent
        self.cache = cache
        self.http = session or requests.Session()
        self.timeout = timeout
        self.cache_seconds = cache_seconds
        self.retry_delays = retry_delays

    def fetch(self, points, start_date, end_date):
        points = list(dict.fromkeys(points))
        start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        end = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc) + timedelta(hours=24)
        hours = int((end - start).total_seconds() // 3600)

        result, missing = {}, []
        for p in points:
            hit = self.cache.get(self._key(p, start_date, end_date)) if self.cache else None
            if hit is not None:
                result[p] = hit
            else:
                missing.append(p)
        if missing:
            with ThreadPoolExecutor(max_workers=8) as pool:
                for p, series in zip(missing, pool.map(lambda p: self._point(p, start, hours), missing)):
                    result[p] = series
                    if self.cache:
                        self.cache.set(self._key(p, start_date, end_date), series, self.cache_seconds)
        return start, result

    @staticmethod
    def _key(p, start, end):
        return f"mn:{p[0]:.2f},{p[1]:.2f}:{start}:{end}"

    def _point(self, point, start, hours):
        params = {"lat": f"{point[0]:.4f}", "lon": f"{point[1]:.4f}"}
        last = None
        for attempt in range(len(self.retry_delays) + 1):
            try:
                resp = self.http.get(URL, params=params, headers={"User-Agent": self.user_agent}, timeout=self.timeout)
            except requests.RequestException as exc:
                last = f"unreachable ({exc})"
            else:
                if resp.status_code == 200:
                    return parse_timeseries(resp.json(), start, hours)
                last = f"HTTP {resp.status_code}"
                if resp.status_code in (400, 403, 404):
                    break
            if attempt < len(self.retry_delays):
                time.sleep(self.retry_delays[attempt])
        raise WeatherError(f"Backup weather service failed: {last}")