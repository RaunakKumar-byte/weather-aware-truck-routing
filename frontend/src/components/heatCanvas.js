import L from "leaflet";

// Colour of each risk level as "r,g,b", matching src/risk.js.
const RGB = ["46,158,107", "227,181,5", "240,138,36", "214,64,47", "91,42,134"];
const ALPHA = [0.35, 0.55, 0.65, 0.7, 0.75];
/**
 * Weather risk layer. Each point is a soft disc in the colour of its own risk level.
 * Discs are painted from lowest to highest risk, so worse weather always sits on top
 * and many calm points never add up to a warm colour (unlike a density heatmap).
 * Points are [lat, lon, level 0-4].
 */
export const HeatCanvas = L.Layer.extend({
  options: { pane: "heat", radiusMeters: 60000 },

  initialize(options) {
    L.setOptions(this, options);
    this._points = [];
  },

  onAdd(map) {
    this._map = map;
    this._canvas = L.DomUtil.create("canvas", "heat-canvas");
    this._canvas.style.pointerEvents = "none";
    map.getPane(this.options.pane).appendChild(this._canvas);
    map.on("moveend zoomend resize", this._reset, this);
    map.on("zoomstart", this._hide, this);
    this._reset();
  },

  onRemove(map) {
    map.off("moveend zoomend resize", this._reset, this);
    map.off("zoomstart", this._hide, this);
    this._canvas.remove();
    this._canvas = null;
  },

  setPoints(points) {
    this._points = points.slice().sort((a, b) => a[2] - b[2]);
    this._draw();
  },

  _hide() {
    if (this._canvas) this._canvas.style.opacity = "0";
  },

  _reset() {
    if (!this._map || !this._canvas) return;
    const size = this._map.getSize();
    const dpr = window.devicePixelRatio || 1;
    this._canvas.width = size.x * dpr;
    this._canvas.height = size.y * dpr;
    this._canvas.style.width = `${size.x}px`;
    this._canvas.style.height = `${size.y}px`;
    this._canvas.style.opacity = "1";
    L.DomUtil.setPosition(this._canvas, this._map.containerPointToLayerPoint([0, 0]));
    this._dpr = dpr;
    this._draw();
  },

  _draw() {
    if (!this._map || !this._canvas) return;
    const size = this._map.getSize();
    const ctx = this._canvas.getContext("2d");
    ctx.setTransform(this._dpr, 0, 0, this._dpr, 0, 0);
    ctx.clearRect(0, 0, size.x, size.y);

    // Keep the discs a fixed size on the ground, so they scale as you zoom.
    const metersPerPixel = (156543.03392 * Math.cos((this._map.getCenter().lat * Math.PI) / 180)) / 2 ** this._map.getZoom();
    const r = Math.min(120, Math.max(16, this.options.radiusMeters / metersPerPixel));

    for (const [lat, lon, level] of this._points) {
      const p = this._map.latLngToContainerPoint([lat, lon]);
      if (p.x < -r || p.y < -r || p.x > size.x + r || p.y > size.y + r) continue;
      const g = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, r);
      g.addColorStop(0, `rgba(${RGB[level]},${ALPHA[level]})`);
      g.addColorStop(0.6, `rgba(${RGB[level]},${ALPHA[level] * 0.6})`);
      g.addColorStop(1, `rgba(${RGB[level]},0)`);
      ctx.fillStyle = g;
      ctx.fillRect(p.x - r, p.y - r, r * 2, r * 2);
    }
  },
});