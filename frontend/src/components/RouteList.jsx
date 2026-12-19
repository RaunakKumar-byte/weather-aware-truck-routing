import { memo } from "react";
import { LEVELS, ROUTE_COLORS, fmtDateTime, fmtDuration, fmtMiles } from "../risk";

function RiskBar({ miles, total }) {
  return (
    <div className="riskbar" role="img" aria-label="Miles by risk level">
      {LEVELS.map((l) => {
        const mi = miles[l.key];
        return mi > 0 ? <span key={l.key} style={{ flexGrow: mi / total, background: l.color }} title={`${l.label}: ${mi} mi`} /> : null;
      })}
    </div>
  );
}

function RouteList({ routes, recommendation, selectedId, onSelect }) {
  const ordered = [...routes].sort((a, b) => a.rank - b.rank);
  return (
    <section aria-label="Route options">
      <div className={`verdict${recommendation.all_blocked ? " blocked" : ""}`}>
        <strong>
          {recommendation.all_blocked
            ? "No route is clear at this departure time"
            : `Take route ${routes.find((r) => r.id === recommendation.route_id).label}`}
        </strong>
        {recommendation.reasons.map((text) => <p key={text}>{text}</p>)}
      </div>
      <ul className="routes">
        {ordered.map((r) => {
          const color = ROUTE_COLORS[routes.indexOf(r)];
          const m = r.summary.miles_by_level;
          const flagged = LEVELS.slice(2).filter((l) => m[l.key] > 0);
          return (
            <li key={r.id}>
              <button
                type="button"
                className={`route${r.id === selectedId ? " selected" : ""}`}
                aria-pressed={r.id === selectedId}
                onClick={() => onSelect(r.id)}
              >
                <span className="badge" style={{ background: color }}>{r.label}</span>
                <span className="route-main">
                  <span className="route-title">
                    <b>{fmtDuration(r.duration_min)}</b>
                    <span>{fmtMiles(r.distance_mi)}</span>
                    {r.id === recommendation.route_id && !recommendation.all_blocked && <span className="tag good">Recommended</span>}
                    {r.tags.map((t) => <span className="tag" key={t}>{t}</span>)}
                  </span>
                  <RiskBar miles={m} total={r.distance_mi} />
                  <span className="route-meta">
                    {flagged.length
                      ? flagged.map((l) => `${l.label} ${Math.round(m[l.key])} mi`).join(", ")
                      : "No High, Severe or No-travel stretches"}
                    {" · average risk "}{r.summary.avg_risk.toFixed(2)}
                  </span>
                  <span className="route-meta">Arrive {fmtDateTime(r.arrival)}</span>
                  {!r.forecast_covered && <span className="route-warn">Part of this trip is past the forecast; the last known hour is used.</span>}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default memo(RouteList);
