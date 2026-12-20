import { memo } from "react";
import { LEVEL_BY_KEY, fmtTime } from "../risk";

function CheckpointTable({ route, onFocus }) {
  return (
    <section aria-label={`Checkpoints for route ${route.label}`}>
      <h2>Route {route.label} checkpoints</h2>
      <div className="table-scroll">
        <table>
          <thead>
            <tr><th>Mile</th><th>ETA</th><th>Risk</th><th>Wind mph</th><th>Rain in/h</th><th>Snow in/h</th></tr>
          </thead>
          <tbody>
            {route.checkpoints.map((c) => {
              const level = LEVEL_BY_KEY[c.risk.level];
              const why = [c.risk.drivers.join(", "), c.risk.load_rule].filter(Boolean).join(" · ");
              return (
                <tr key={c.mile} onClick={() => onFocus({ lat: c.lat, lon: c.lon })} title={why || undefined}>
                  <td>{Math.round(c.mile)}</td>
                  <td>{fmtTime(c.eta)}{!c.forecast_covered && " *"}</td>
                  <td><span className="pill" style={{ background: level.color, color: level.ink }}>{level.label}</span></td>
                  <td>{Math.round(c.weather.wind_mph)}</td>
                  <td>{c.weather.rain_in_hr.toFixed(2)}</td>
                  <td>{c.weather.snow_in_hr.toFixed(2)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="hint">Select a row to find it on the map. Hover a risk label for what drove it. * Beyond the forecast.</p>
    </section>
  );
}

export default memo(CheckpointTable);