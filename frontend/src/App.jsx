import { useCallback, useMemo, useRef, useState } from "react";
import { analyzeTrip } from "./api";
import TripForm from "./components/TripForm";
import RouteList from "./components/RouteList";
import CheckpointTable from "./components/CheckpointTable";
import MapPanel from "./components/MapPanel";

export default function App() {
  const [result, setResult] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [focus, setFocus] = useState(null);
  const controller = useRef();

  const run = useCallback(async (payload) => {
    controller.current?.abort();
    controller.current = new AbortController();
    setBusy(true);
    setError("");
    try {
      const data = await analyzeTrip(payload, controller.current.signal);
      setResult(data);
      setSelectedId(data.recommendation.route_id);
    } catch (err) {
      if (err.name !== "AbortError") setError(err.message);
    } finally {
      setBusy(false);
    }
  }, []);

  const selected = useMemo(() => result?.routes.find((r) => r.id === selectedId), [result, selectedId]);

  return (
    <div className="app">
      <aside className="side">
        <header>
          <h1>Weather-aware truck routing</h1>
          <p>Compare three routes by the weather your truck will actually meet, when it gets there.</p>
        </header>
        <TripForm busy={busy} onSubmit={run} />
        {busy && <p className="status" role="status">Finding routes and reading forecasts. Long trips can take up to 20 seconds.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        {result && !busy && (
          <>
            {result.meta.warnings.map((w) => <p className="notice" key={w}>{w}</p>)}
            <RouteList routes={result.routes} recommendation={result.recommendation} selectedId={selectedId} onSelect={setSelectedId} />
            {selected && <CheckpointTable route={selected} onFocus={(p) => setFocus({ ...p, n: Date.now() })} />}
          </>
        )}
      </aside>
      <MapPanel result={result} selectedId={selectedId} onSelect={setSelectedId} focus={focus} />
    </div>
  );
}
