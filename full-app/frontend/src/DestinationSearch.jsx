import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";

const TRY = ["Goa", "Manali", "Jaipur", "Kolkata", "Paris", "Bali", "Tokyo", "Santorini"];

export default function DestinationSearch({ value, onPick, label = "Where to?", showTry = true }) {
  const [q, setQ] = useState(value ? value.name : "");
  const [rows, setRows] = useState([]);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const timer = useRef();

  useEffect(() => { if (value) setQ(value.name); }, [value]);

  const search = (text) => {
    setQ(text);
    setErr("");
    clearTimeout(timer.current);
    if (text.trim().length < 2) { setRows([]); return; }
    timer.current = setTimeout(async () => {
      setBusy(true);
      try {
        const r = await api.geocode(text.trim());
        setRows(r);
        setOpen(true);
        if (!r.length) setErr("No place found. Check the spelling or try a nearby bigger town.");
      } catch (e) { setErr(e.message); } finally { setBusy(false); }
    }, 450);
  };
  const choose = (d) => { onPick(d); setQ(d.name); setOpen(false); setRows([]); };
  const quick = async (name) => {
    setBusy(true); setErr("");
    try { const r = await api.geocode(name); if (r[0]) choose(r[0]); else setErr("Place not found."); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };

  return (
    <div className="dest">
      <label htmlFor="dest-input">{label}</label>
      <input id="dest-input" value={q} onChange={(e) => search(e.target.value)} onFocus={() => rows.length && setOpen(true)} placeholder="City, beach, mountain, island or country" autoComplete="off" aria-expanded={open} />
      {busy && <span className="spinner" aria-label="Searching" />}
      {open && rows.length > 0 && (
        <ul className="suggest" role="listbox">
          {rows.map((r, i) => (
            <li key={i} role="option"><button type="button" onClick={() => choose(r)}><b>{r.name}</b><span>{r.label}</span></button></li>
          ))}
        </ul>
      )}
      {err && <p className="field-error" role="alert">{err}</p>}
      {showTry && !value && (
        <p className="try">Try: {TRY.map((t) => <button type="button" key={t} onClick={() => quick(t)}>{t}</button>)}</p>
      )}
    </div>
  );
}
