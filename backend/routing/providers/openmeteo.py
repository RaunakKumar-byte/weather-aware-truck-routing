"""Hourly forecast from Open-Meteo (free, no key). Units are requested as mph and inches."""
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

from ..errors import WeatherError

URL = "https://api.open-meteo.com/v1/forecast"
BATCH = 100                      # locations per request: fewer calls means fewer chances to be rate limited
RETRY_DELAYS = (1.5, 4, 9, 16)   # seconds between attempts; about 30 s in total, well under the 120 s worker timeout
MAX_WAIT = 20
HOURLY = "wind_speed_10m,wind_gusts_10m,rain,snowfall"


@dataclass
class Series:
    """Hourly values for one point. Index 0 is `start` (UTC)."""
    wind: list
    gust: list
    rain: list
    snow: list


def _retry_after_seconds(resp):
    try:
        return float(resp.headers.get("Retry-After", ""))
    except ValueError:
        return None


def snap(lat, lon, step=0.05):
    """Snap to a ~3 mile grid so nearby checkpoints share one forecast lookup."""
    return (round(round(lat / step) * step, 4), round(round(lon / step) * step, 4))


class OpenMeteoClient:
    name = "open-meteo"
    
    def __init__(self, cache=None, session=None, timeout=30, cache_seconds=1800, retry_delays=RETRY_DELAYS):
        self.retry_delays = retry_delays
        self.cache = cache
        self.http = session or requests.Session()
        self.timeout = timeout
        self.cache_seconds = cache_seconds

    def fetch(self, points, start_date, end_date):
        """points: iterable of snapped (lat, lon). Returns (start_datetime_utc, {point: Series})."""
        points = list(dict.fromkeys(points))
        result, missing = {}, []
        for p in points:
            hit = self.cache.get(self._key(p, start_date, end_date)) if self.cache else None
            if hit is not None:
                result[p] = hit
            else:
                missing.append(p)

        batches = [missing[i:i + BATCH] for i in range(0, len(missing), BATCH)]
        if batches:
            with ThreadPoolExecutor(max_workers=2) as pool:
                for batch, series_list in zip(batches, pool.map(lambda b: self._request(b, start_date, end_date), batches)):
                    for p, s in zip(batch, series_list):
                        result[p] = s
                        if self.cache:
                            self.cache.set(self._key(p, start_date, end_date), s, self.cache_seconds)
        start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        return start, result

    @staticmethod
    def _key(p, start, end):
        return f"om:{p[0]:.2f},{p[1]:.2f}:{start}:{end}"

    def _request(self, batch, start_date, end_date):
        params = {
            "latitude": ",".join(str(p[0]) for p in batch),
            "longitude": ",".join(str(p[1]) for p in batch),
            "hourly": HOURLY,
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "UTC",
            "start_date": start_date,
            "end_date": end_date,
        }
        last, rate_limited = None, False
        for attempt in range(len(RETRY_DELAYS) + 1):
            retry_after = None
            try:
                resp = self.http.get(URL, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last = f"unreachable ({exc})"
            else:
                if resp.status_code == 200:
                    return self._parse(resp.json(), len(batch))
                if resp.status_code == 400:
                    reason = resp.json().get("reason", "bad request")
                    raise WeatherError(f"Weather service rejected the request: {reason}")
                last = f"HTTP {resp.status_code}"
                if resp.status_code == 429:
                    rate_limited = True
                    retry_after = _retry_after_seconds(resp)
            if attempt == len(RETRY_DELAYS):
                break
            delay = RETRY_DELAYS[attempt]
            if retry_after:
                delay = min(max(delay, retry_after), MAX_WAIT)
            time.sleep(delay)
        if rate_limited:
            raise WeatherError(
                "The free weather service is rate-limiting this server right now. "
                "Wait a minute and try again."
            )
        raise WeatherError(f"Weather service failed after retries: {last}")

    @staticmethod
    def _parse(data, expected):
        items = data if isinstance(data, list) else [data]
        if len(items) != expected:
            raise WeatherError("Weather service returned an unexpected number of locations.")

        def clean(values):
            return [0.0 if v is None else float(v) for v in values]

        out = []
        for item in items:
            h = item["hourly"]
            out.append(Series(clean(h["wind_speed_10m"]), clean(h["wind_gusts_10m"]), clean(h["rain"]), clean(h["snowfall"])))
        return out