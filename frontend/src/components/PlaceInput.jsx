import { useEffect, useRef, useState } from "react";
import { searchPlaces } from "../api";

const shorten = (label) => label.split(",").slice(0, 3).join(",").trim();

export default function PlaceInput({ id, label, value, onChange }) {
  const [text, setText] = useState(value?.label ?? "");
  const [options, setOptions] = useState([]);
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState("");
  const timer = useRef();
  const controller = useRef();

  // Keep the box in step when a place is set from outside (the example trip button).
  useEffect(() => {
    if (value) setText(value.label);
  }, [value]);

  useEffect(() => () => { clearTimeout(timer.current); controller.current?.abort(); }, []);

  function handleInput(event) {
    const next = event.target.value;
    setText(next);
    onChange(null); // a half-typed place is not a place yet
    clearTimeout(timer.current);
    controller.current?.abort();
    if (next.trim().length < 3) {
      setOptions([]);
      setStatus("");
      return;
    }
    timer.current = setTimeout(async () => {
      controller.current = new AbortController();
      setStatus("Searching…");
      try {
        const results = await searchPlaces(next, controller.current.signal);
        setOptions(results);
        setOpen(true);
        setStatus(results.length ? "" : "No matching places.");
      } catch (err) {
        if (err.name !== "AbortError") setStatus(err.message);
      }
    }, 350);
  }

  function choose(place) {
    const short = shorten(place.label);
    setText(short);
    setOpen(false);
    setOptions([]);
    setStatus("");
    onChange({ label: short, lat: place.lat, lon: place.lon });
  }

  return (
    <div
      className="field place"
      onBlur={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}
    >
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        onChange={handleInput}
        onFocus={() => options.length && setOpen(true)}
        onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
        placeholder="City, address or place"
        autoComplete="off"
        aria-invalid={!value && text.length > 2 ? "true" : undefined}
      />
      {value && <span className="place-ok">Location set</span>}
      {status && <span className="hint">{status}</span>}
      {open && options.length > 0 && (
        <ul className="options" role="listbox">
          {options.map((o) => (
            <li key={`${o.lat},${o.lon}`} role="option">
              <button type="button" onClick={() => choose(o)}>{o.label}</button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
