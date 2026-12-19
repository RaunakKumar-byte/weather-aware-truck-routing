import { memo, useEffect, useMemo, useState } from "react";
import { LEVELS } from "../risk";

const hourFmt = new Intl.DateTimeFormat(undefined, { weekday: "short", hour: "numeric" });

function HeatSlider({ heatmap, hour, onHour, showHeat, onShowHeat }) {
  const [playing, setPlaying] = useState(false);

  // Worst risk anywhere in the corridor for each hour: a quick read of when the weather turns.
  const worst = useMemo(
    () => Array.from({ length: heatmap.hours }, (_, h) => heatmap.points.reduce((m, p) => Math.max(m, p[2][h]), 0)),
    [heatmap],
  );

  useEffect(() => {
    if (!playing) return undefined;
    const id = setInterval(() => onHour((h) => (h >= heatmap.hours - 1 ? 0 : h + 1)), 450);
    return () => clearInterval(id);
  }, [playing, heatmap.hours, onHour]);

  const when = new Date(new Date(heatmap.start).getTime() + hour * 3600_000);
  return (
    <div className="heat-panel">
      <div className="heat-head">
        <div>
          <b>{hour === 0 ? "At departure" : `+${hour} h after departure`}</b>
          <span className="heat-time">{hourFmt.format(when)}</span>
        </div>
        <label className="check">
          <input type="checkbox" checked={showHeat} onChange={(e) => onShowHeat(e.target.checked)} />
          Show heatmap
        </label>
      </div>
      <div className="ribbon" aria-hidden="true">
        {worst.map((w, h) => (
          <button key={h} type="button" tabIndex={-1} className={h === hour ? "on" : ""} style={{ background: LEVELS[w].color }} onClick={() => onHour(h)} title={`+${h} h: worst ${LEVELS[w].label}`} />
        ))}
      </div>
      <div className="heat-controls">
        <button type="button" className="play" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause forecast" : "Play forecast"}>
          {playing ? "Pause" : "Play"}
        </button>
        <input
          type="range" min="0" max={heatmap.hours - 1} step="1" value={hour}
          onChange={(e) => { setPlaying(false); onHour(Number(e.target.value)); }}
          aria-label="Forecast hour after departure" aria-valuetext={`${hour} hours after departure`}
        />
      </div>
      <ul className="legend">
        {LEVELS.map((l) => <li key={l.key}><i style={{ background: l.color }} />{l.label}</li>)}
      </ul>
    </div>
  );
}

export default memo(HeatSlider);
