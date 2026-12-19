# Architecture

Request flow for `POST /api/analyze`:

1. `views.py` validates input (`serializers.py`) and builds the provider clients.
2. `service.get_route_options` asks the router for alternatives, filling gaps with detour waypoints.
3. `geometry.py` computes cumulative miles and minutes, checkpoint marks and the stretch each checkpoint covers.
4. `providers/openmeteo.py` fetches hourly forecasts for all snapped checkpoint points in parallel, with caching.
5. `risk.assess` classifies each checkpoint; `recommend.summarize` and `recommend.recommend` rank the routes.
6. The 0-48 h heatmap scores are computed once and returned, so the slider needs no further requests.

Frontend: `App` holds the result and selected route. `MapPanel` owns the slider hour, so dragging it only re-renders `MapView` and `HeatSlider`.
