import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { LEVELS, LEVEL_BY_KEY, ROUTE_COLORS, fmtTime } from "../risk";

let heatPlugin;
function loadHeatPlugin() {
  // leaflet.heat is a plain script that expects a global L.
  if (!heatPlugin) {
    window.L = L;
    heatPlugin = import("leaflet.heat");
  }
  return heatPlugin;
}

const HEAT_GRADIENT = { 0.0: "#2e9e6b", 0.3: "#e3b505", 0.55: "#f08a24", 0.8: "#d6402f", 1.0: "#5b2a86" };
const heatRadius = (zoom) => Math.min(70, 10 + zoom * 4);

export default function MapView({ routes, selectedId, onSelect, heatmap, hour, showHeat, focus }) {
  const el = useRef(null);
  const map = useRef(null);
  const routeLayer = useRef(null);
  const renderer = useRef(null);
  const heat = useRef(null);
  const frame = useRef(0);
  const latest = useRef({});
  latest.current = { heatmap, hour, showHeat };

  // One-time map setup.
  useEffect(() => {
    const m = L.map(el.current, { zoomControl: true, preferCanvas: true }).setView([39.5, -98.35], 4);
   L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors",
  maxZoom: 19,
}).addTo(m);
    // Routes live in their own pane above the heat canvas so the heatmap never hides them.
    m.createPane("routes").style.zIndex = 450;
    renderer.current = L.canvas({ pane: "routes", padding: 0.3 });
    routeLayer.current = L.layerGroup().addTo(m);

    loadHeatPlugin().then(() => {
      if (!map.current) return;
      heat.current = L.heatLayer([], { radius: heatRadius(m.getZoom()), blur: 22, max: 1, minOpacity: 0.3, gradient: HEAT_GRADIENT }).addTo(m);
      paintHeat();
    });
    m.on("zoomend", () => heat.current?.setOptions({ radius: heatRadius(m.getZoom()) }));

    const resize = new ResizeObserver(() => m.invalidateSize());
    resize.observe(el.current);
    map.current = m;
    return () => { resize.disconnect(); cancelAnimationFrame(frame.current); m.remove(); map.current = null; heat.current = null; };
  }, []);

  // Heatmap: the slider only changes `hour`, which re-weights points already in memory.
  function paintHeat() {
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      const { heatmap: h, hour: hr, showHeat: on } = latest.current;
      if (!heat.current) return;
      heat.current.setLatLngs(on && h ? h.points.map(([lat, lon, scores]) => [lat, lon, LEVELS[scores[hr]].weight]) : []);
    });
  }
  useEffect(paintHeat, [heatmap, hour, showHeat]);

  // Routes, checkpoints and endpoints. Re-drawn when the data or the selected route changes.
  useEffect(() => {
    const group = routeLayer.current;
    if (!group || !routes) return;
    group.clearLayers();
    const opts = { renderer: renderer.current, pane: "routes" };
    routes.forEach((r, i) => {
      const color = ROUTE_COLORS[i];
      const selected = r.id === selectedId;
      const all = r.segments.flatMap((s) => s.coords);
      if (!selected) {
        L.polyline(all, { ...opts, color, weight: 5, opacity: 0.7, dashArray: "2 9", lineCap: "round" })
          .on("click", () => onSelect(r.id))
          .bindTooltip(`Route ${r.label}: click to select`, { sticky: true })
          .addTo(group);
      }
    });
    const chosen = routes.find((r) => r.id === selectedId);
    if (chosen) {
      L.polyline(chosen.segments.flatMap((s) => s.coords), { ...opts, color: "#ffffff", weight: 11, opacity: 0.95, interactive: false }).addTo(group);
      chosen.segments.forEach((s) => L.polyline(s.coords, { ...opts, color: LEVEL_BY_KEY[s.level].color, weight: 6, interactive: false, lineCap: "butt" }).addTo(group));
      chosen.checkpoints.forEach((c) => {
        const lv = LEVEL_BY_KEY[c.risk.level];
        L.circleMarker([c.lat, c.lon], { ...opts, radius: 5, color: "#1e2227", weight: 1.5, fillColor: lv.color, fillOpacity: 1 })
          .bindTooltip(() => `<b>Mile ${Math.round(c.mile)}</b> · ${fmtTime(c.eta)}<br>${lv.label}: wind ${Math.round(c.weather.wind_mph)} mph, rain ${c.weather.rain_in_hr.toFixed(2)}, snow ${c.weather.snow_in_hr.toFixed(2)} in/h`)
          .addTo(group);
      });
      const first = chosen.checkpoints[0];
      const last = chosen.checkpoints[chosen.checkpoints.length - 1];
      [[first, "Start"], [last, "End"]].forEach(([c, text]) =>
        L.marker([c.lat, c.lon], { icon: L.divIcon({ className: "pin", html: `<span>${text}</span>`, iconSize: [0, 0] }), interactive: false }).addTo(group));
    }
  }, [routes, selectedId]);

  // Zoom to the trip only when a new result arrives, not on every route selection.
  useEffect(() => {
    if (!map.current || !routes) return;
    const bounds = L.latLngBounds(routes.flatMap((r) => r.segments.flatMap((s) => s.coords)));
    if (bounds.isValid()) map.current.fitBounds(bounds, { padding: [48, 48] });
  }, [routes]);

  useEffect(() => {
    if (focus && map.current) map.current.setView([focus.lat, focus.lon], Math.max(map.current.getZoom(), 9), { animate: true });
  }, [focus]);

  return <div ref={el} className="map" role="application" aria-label="Route map" />;
}
