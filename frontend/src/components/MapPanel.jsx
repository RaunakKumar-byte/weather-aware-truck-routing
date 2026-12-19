import { useEffect, useState } from "react";
import MapView from "./MapView";
import HeatSlider from "./HeatSlider";

// The slider's hour lives here, so dragging it re-renders only the map and slider, not the sidebar.
export default function MapPanel({ result, selectedId, onSelect, focus }) {
  const [hour, setHour] = useState(0);
  const [showHeat, setShowHeat] = useState(true);
  useEffect(() => setHour(0), [result]); // a new trip starts the slider at departure
  return (
    <div className="map-wrap">
      <MapView
        routes={result?.routes}
        selectedId={selectedId}
        onSelect={onSelect}
        heatmap={result?.heatmap}
        hour={hour}
        showHeat={showHeat}
        focus={focus}
      />
      {result && (
        <HeatSlider heatmap={result.heatmap} hour={hour} onHour={setHour} showHeat={showHeat} onShowHeat={setShowHeat} />
      )}
      {!result && <div className="map-empty">Enter a trip to see three route options and the weather along each one.</div>}
    </div>
  );
}
