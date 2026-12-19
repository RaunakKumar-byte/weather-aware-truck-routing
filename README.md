# Weather-aware truck routing

A React + Django app that compares three routes for a truck by the weather the truck will actually meet, at the time it gets there, and recommends the safest one.

Enter an origin, destination, departure time and load weight. The app:

1. Requests three route options from a routing API.
2. Places a checkpoint every 10, 25 or 50 miles (your choice) along each route.
3. Estimates when the truck reaches each checkpoint and reads the forecast for that hour.
4. Classifies each checkpoint (Low, Moderate, High, Severe, No Travel) using the wind, rain and snow thresholds and the load rules.
5. Ranks the routes and explains the recommendation.
6. Draws every route, its checkpoints, ETAs and risk on a map, with a 0 to 48 hour weather heatmap and slider.

Live app: _add your hosted URL_  ·  Walkthrough: _add your Loom link_

Shortcuts: `make install`, `make backend`, `make frontend`, `make test`, or `docker compose up --build`.

## Run it locally

Requirements: Python 3.11+ and Node 20+.

```bash
# Terminal 1: API on :8000
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1 GEOCODER_USER_AGENT="truck-routing-dev (you@example.com)"
python manage.py runserver

# Terminal 2: UI on :5173 (proxies /api to :8000)
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and press "Fill in an example trip".

Tests (no network, no Django needed for the logic tests):

```bash
cd backend
python -m unittest discover -s routing/tests -t . -v
```

## Architecture

```
React (Vite) ──POST /api/analyze──►  Django REST
  Leaflet map                         routing/service.py   orchestrates one analysis
  heat slider (client only)           routing/risk.py      classification + load rules   (pure)
                                      routing/recommend.py ranking + explanation         (pure)
                                      routing/geometry.py  distance, sampling, ETA       (pure)
                                      providers/osrm.py        routes   (OSRM / Mapbox)
                                      providers/openmeteo.py   hourly forecast (batched, cached)
                                      providers/nominatim.py   place search
```

The risk, ranking and geometry modules have no Django or network imports, so they are tested directly. `service.py` takes its routing and weather clients as arguments, so the whole pipeline is tested with fakes.

## How the key calculations work

**Three routes.** OSRM (or Mapbox) returns alternatives when they exist, but often fewer than three, especially on long trips. If fewer than three clearly different routes come back, the app routes through detour waypoints placed either side of the main route and keeps the ones that are not near-duplicates (a route counts as a duplicate when more than 90% of its sampled points lie within about two miles of an existing route) and not more than 1.8× the length of the best route.

**ETA at each checkpoint.** The router's per-segment durations are accumulated along the geometry, so slow and fast stretches are respected, then scaled so the total matches the route duration. Routing APIs without a truck profile give car times, so every duration is multiplied by `TRUCK_TIME_FACTOR` (default 1.15). The ETA is `departure + cumulative minutes at that mile`, and the forecast hour used is the nearest hour to that ETA.

**What a checkpoint represents.** A checkpoint speaks for the road from halfway back to the previous checkpoint to halfway forward to the next. That gives every mile of the route exactly one risk level, including the final partial stretch, and the miles per level always add up to the route length.

**Risk classification.**

| Condition | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind | <25 mph | 25–34 | 35–44 | 45–54 | ≥55 mph |
| Rain | <0.10 in/hr | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00 |
| Snow | <0.5 in/hr | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0 |

The checkpoint level is the worst of the three metrics, then the load rules are applied and can only raise it:

- wind ≥ 55 mph: No Travel for any load
- wind 45–54 mph and load over 30,000 lb: No Travel
- wind 35–44 mph and load over 40,000 lb: at least Severe

**Boundary decisions** (the brief's table has shared edge values such as 0.25 in both Moderate and High): bands are lower-inclusive, so 0.25 in/hr rain is High and 25 mph wind is Moderate. Rain and snow reach No Travel only when strictly above 1.00 and 3.0, as written in the brief; wind reaches it at 55. Loads of exactly 30,000 or 40,000 lb are not "over" the limit. All of this is covered by tests in `test_risk.py`.

**Wind metric.** The default is sustained 10 m wind speed. Set `WIND_METRIC=gust` to classify on gusts instead, which is more conservative for high-sided trailers.

**Recommendation.** Routes are compared in this order:

1. Fewest No Travel miles (added by me: a route that crosses No Travel weather should never beat one that does not)
2. Fewest Severe miles
3. Fewest High miles
4. Lowest average risk (mile-weighted, level 0 to 4)
5. Shortest travel time

Miles are rounded to the nearest whole mile (average risk to two decimals, time to the minute) before comparing, so tiny floating-point differences cannot decide a route. The response says which criterion decided the result, and flags the case where every route crosses No Travel weather.

## Map, heatmap and performance

- The forecast for all 49 hours (0 to 48 hours after departure) is read once, converted to a risk level for every corridor point, and sent to the browser as small integers. **Moving the slider makes no network calls**: it only changes an hour index and re-weights points already in memory.
- The slider's state lives in the map panel, so dragging it does not re-render the route list or checkpoint table. Heat updates are coalesced with `requestAnimationFrame`.
- Routes and checkpoints use a canvas renderer in their own map pane above the heat layer. Route geometry is split per risk level, merged where neighbours share a level, and simplified server-side (Douglas-Peucker, about 40 m tolerance).
- Forecast lookups snap to a ~3 mile grid, are fetched in parallel batches, retried with backoff, and cached for 30 minutes. If a trip would need more than 450 distinct forecast points, the checkpoint spacing is widened and the UI says so.
- Heat hour 0 is the departure hour. The ribbon above the slider shows the worst risk anywhere on the corridor for each hour.

## API

`POST /api/analyze`

```json
{
  "origin": {"lat": 39.7392, "lon": -104.9903, "label": "Denver"},
  "destination": {"lat": 41.8781, "lon": -87.6298, "label": "Chicago"},
  "departure": "2026-12-20T14:00:00Z",
  "load_lb": 42000,
  "interval_miles": 25
}
```

Returns `routes[]` (summary, checkpoints with ETA, weather and risk, risk-coloured `segments`), `recommendation`, `heatmap` and `meta`. `GET /api/geocode?q=` returns place suggestions and `GET /api/health` is the health check.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `MAPBOX_TOKEN` | Use Mapbox Directions instead of the OSRM demo server | empty |
| `GEOCODER_USER_AGENT` | Required by Nominatim; include contact details | placeholder |
| `GEOCODER_COUNTRIES` | Limit place search, e.g. `us,ca,mx` | worldwide |
| `TRUCK_TIME_FACTOR` | Scale car ETAs toward truck speeds | 1.15 |
| `WIND_METRIC` | `sustained` or `gust` | sustained |
| `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_DEBUG` | Django basics | dev defaults |

## Deploying

One container serves everything: the Dockerfile builds the React app, then Django serves the API and the built files through WhiteNoise. `render.yaml` is ready for Render (create a Blueprint from the repo). Railway and Fly work the same way from the Dockerfile. Free tiers sleep when idle, so open the app once before sharing the link.

## Known limitations

- **Car routing, not truck routing.** OSRM and Mapbox's standard profile ignore height, weight and hazmat restrictions. ETAs are scaled, but routes are not truck-legal by construction. A truck-aware provider (HERE, Google Routes, GraphHopper truck profile) would slot in behind `OsrmClient`.
- **The public OSRM server is a demo.** It is rate limited and has no uptime promise. Set `MAPBOX_TOKEN` for anything beyond a demo.
- **Time zones.** Departure is read in your browser's time zone and times are shown in it. Checkpoint times are not converted to each location's local time.
- **Forecast, not observation.** Open-Meteo hourly values are model output at roughly 2 to 11 km resolution. Snowfall is Open-Meteo's `snowfall` field in inches per hour.
- **Weather is point-sampled.** Conditions between checkpoints are assumed equal to the nearest checkpoint.
- **Forecast horizon.** Departures more than about 12 days out are rejected; ETAs beyond the data reuse the last hour and are flagged with an asterisk.

## Walkthrough checklist (5 to 10 minutes)

1. Run the example trip and show the three routes and the recommendation reason.
2. Show a checkpoint's ETA, weather and risk; change the load weight and show the load rule escalate a level.
3. Drag the slider and point out there are no network calls.
4. Walk through `risk.py`, `recommend.py` and their tests, then `service.py`.
5. State the assumptions and limitations above.
