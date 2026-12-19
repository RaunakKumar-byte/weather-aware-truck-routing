import { useState } from "react";
import PlaceInput from "./PlaceInput";
import { tzName } from "../risk";

function nextHourLocal() {
  const d = new Date(Date.now() + 3600_000);
  d.setMinutes(0, 0, 0);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
}

const EXAMPLE = {
  origin: { label: "Denver, Colorado", lat: 39.7392, lon: -104.9903 },
  destination: { label: "Chicago, Illinois", lat: 41.8781, lon: -87.6298 },
};

export default function TripForm({ busy, onSubmit }) {
  const [origin, setOrigin] = useState(null);
  const [destination, setDestination] = useState(null);
  const [departure, setDeparture] = useState(nextHourLocal);
  const [load, setLoad] = useState(42000);
  const [interval, setInterval] = useState(25);

  const ready = origin && destination && departure && load !== "";

  function submit(event) {
    event.preventDefault();
    if (!ready || busy) return;
    onSubmit({
      origin,
      destination,
      departure: new Date(departure).toISOString(), // the browser's local time, sent as UTC
      load_lb: Number(load),
      interval_miles: Number(interval),
    });
  }

  return (
    <form className="trip-form" onSubmit={submit}>
      <PlaceInput id="origin" label="From" value={origin} onChange={setOrigin} />
      <PlaceInput id="destination" label="To" value={destination} onChange={setDestination} />
      <div className="row">
        <div className="field">
          <label htmlFor="departure">Departure</label>
          <input id="departure" type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} />
          <span className="hint">Your time zone ({tzName()})</span>
        </div>
        <div className="field narrow">
          <label htmlFor="load">Load (lb)</label>
          <input id="load" type="number" min="0" max="120000" step="500" value={load} onChange={(e) => setLoad(e.target.value)} />
        </div>
      </div>
      <div className="field">
        <label htmlFor="interval">Check the weather</label>
        <select id="interval" value={interval} onChange={(e) => setInterval(e.target.value)}>
          <option value={10}>Every 10 miles (most detail)</option>
          <option value={25}>Every 25 miles</option>
          <option value={50}>Every 50 miles (fastest)</option>
        </select>
      </div>
      <div className="actions">
        <button className="primary" type="submit" disabled={!ready || busy}>
          {busy ? "Checking routes and weather…" : "Find the safest route"}
        </button>
        <button type="button" className="link" onClick={() => { setOrigin(EXAMPLE.origin); setDestination(EXAMPLE.destination); }}>
          Fill in an example trip
        </button>
      </div>
    </form>
  );
}
