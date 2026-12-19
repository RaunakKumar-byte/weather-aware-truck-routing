"""Place search (autocomplete) via OpenStreetMap Nominatim."""
import requests

from ..errors import GeocodeError

URL = "https://nominatim.openstreetmap.org/search"


class NominatimClient:
    def __init__(self, user_agent, countries=None, cache=None, session=None):
        self.user_agent = user_agent
        self.countries = countries
        self.cache = cache
        self.http = session or requests.Session()

    def search(self, query, limit=5):
        query = query.strip()
        if len(query) < 3:
            return []
        key = f"geo:{query.lower()}"
        if self.cache and (hit := self.cache.get(key)) is not None:
            return hit
        params = {"q": query, "format": "jsonv2", "limit": limit, "addressdetails": 0}
        if self.countries:
            params["countrycodes"] = self.countries
        try:
            resp = self.http.get(URL, params=params, headers={"User-Agent": self.user_agent}, timeout=10)
        except requests.RequestException as exc:
            raise GeocodeError(f"Place search is unreachable: {exc}") from exc
        if resp.status_code != 200:
            raise GeocodeError(f"Place search returned HTTP {resp.status_code}.")
        places = [{"label": r["display_name"], "lat": float(r["lat"]), "lon": float(r["lon"])} for r in resp.json()]
        if self.cache:
            self.cache.set(key, places, 86400)
        return places
