// Shared risk vocabulary. Colours are also used by the map, so keep them in one place.
export const LEVELS = [
  { key: "low", label: "Low", color: "#2e9e6b", ink: "#ffffff", weight: 0.12 },
  { key: "moderate", label: "Moderate", color: "#e3b505", ink: "#1e2227", weight: 0.35 },
  { key: "high", label: "High", color: "#f08a24", ink: "#1e2227", weight: 0.6 },
  { key: "severe", label: "Severe", color: "#d6402f", ink: "#ffffff", weight: 0.85 },
  { key: "no_travel", label: "No travel", color: "#5b2a86", ink: "#ffffff", weight: 1 },
];
export const LEVEL_BY_KEY = Object.fromEntries(LEVELS.map((l) => [l.key, l]));
export const ROUTE_COLORS = ["#0f5ba7", "#b5179e", "#475569"];

export const tzName = () => Intl.DateTimeFormat().resolvedOptions().timeZone;

const timeFmt = new Intl.DateTimeFormat(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" });
const dayFmt = new Intl.DateTimeFormat(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

export const fmtTime = (iso) => timeFmt.format(new Date(iso));
export const fmtDateTime = (iso) => dayFmt.format(new Date(iso));

export function fmtDuration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = Math.round(minutes % 60);
  return h ? `${h} h ${String(m).padStart(2, "0")} min` : `${m} min`;
}

export const fmtMiles = (mi) => `${Math.round(mi).toLocaleString()} mi`;
