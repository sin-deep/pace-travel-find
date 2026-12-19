import { useEffect, useRef, useState } from "react";
import DestinationSearch from "./DestinationSearch.jsx";
import MapView from "./MapView.jsx";
import { api } from "./api.js";
import { useFormat } from "./settings.js";

/** One place for "where am I": live GPS or a searched place. pos = {lat,lng,label,live,accuracy} */
export function LocationBar({ pos, setPos }) {
  const [err, setErr] = useState("");
  const watch = useRef(null);
  const stop = () => { if (watch.current != null) navigator.geolocation.clearWatch(watch.current); watch.current = null; setPos((p) => (p ? { ...p, live: false } : p)); };
  useEffect(() => () => { if (watch.current != null) navigator.geolocation.clearWatch(watch.current); }, []);
  const start = () => {
    setErr("");
    if (!navigator.geolocation) { setErr("This browser has no location support. Search a place instead."); return; }
    watch.current = navigator.geolocation.watchPosition(
      (p) => setPos({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy, live: true, label: "Your live location" }),
      (e) => { setErr(e.code === 1 ? "Location is blocked. Allow it in your browser's site settings, or search a place instead." : "Could not get your location. Search a place instead."); watch.current = null; },
      { enableHighAccuracy: true, maximumAge: 10000, timeout: 20000 },
    );
  };
  return (
    <div className="locbar">
      <div className="loc-actions">
        {pos?.live ? <button className="primary" onClick={stop}>Stop tracking me</button> : <button className="primary" onClick={start}>Use my live location</button>}
        <span className="muted">{pos ? `${pos.label}${pos.live ? ` (accurate to about ${Math.round(pos.accuracy || 0)} m)` : ""}` : "Not set yet"}</span>
      </div>
      <DestinationSearch label="Or search a place" showTry={false} value={null} onPick={(d) => setPos({ lat: d.lat, lng: d.lng, label: d.name, live: false })} />
      {err && <p className="field-error" role="alert">{err}</p>}
    </div>
  );
}

const FEMALE = (t) => (t.female === "yes" ? "Women's" : t.unisex === "yes" ? "Unisex" : t.male === "yes" ? "Check signage" : "Gender not tagged");

export function Item({ it, active, onClick, women }) {
  const f = useFormat();
  const t = it.tags || {};
  const bits = [t.cuisine && t.cuisine.replace(/;/g, ", ").replace(/_/g, " "), t.opening_hours, t.stars && `${t.stars} stars`, t.fee === "yes" ? `Fee ${t.charge || ""}`.trim() : t.fee === "no" ? "Free" : null, t.access && t.access !== "yes" ? `Access: ${t.access}` : null, t.wheelchair === "yes" ? "Wheelchair access" : null].filter(Boolean);
  return (
    <li className={`item ${active ? "is-active" : ""}`} onClick={onClick}>
      <div className="item-top"><b>{it.name}</b><span>{f.distM(it.distance_m)}</span></div>
      <p className="muted">{it.type}{women && it.type === "toilets" ? ` · ${FEMALE(t)}` : ""}{bits.length ? ` · ${bits.join(" · ")}` : ""}</p>
      <p className="links">
        <a href={`https://www.google.com/maps/dir/?api=1&destination=${it.lat},${it.lng}`} target="_blank" rel="noreferrer">Directions</a>
        {it.phone && <a href={`tel:${it.phone.replace(/\s/g, "")}`}>Call {it.phone}</a>}
        {it.website && <a href={it.website} target="_blank" rel="noreferrer">Website</a>}
        {it.email && <a href={`mailto:${it.email}`}>{it.email}</a>}
      </p>
    </li>
  );
}

/** List + map for one kind around pos. Refetches when you move more than 150 m. */
export function NearbyPanel({ pos, kind, radius, women, height = 340 }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [active, setActive] = useState(null);
  const last = useRef(null);
  useEffect(() => {
    if (!pos) return;
    const key = `${kind}|${radius}`;
    const moved = last.current && last.current.key === key ? Math.hypot((pos.lat - last.current.lat) * 111000, (pos.lng - last.current.lng) * 111000 * Math.cos((pos.lat * Math.PI) / 180)) : Infinity;
    if (moved < 150) return;
    last.current = { key, lat: pos.lat, lng: pos.lng };
    setErr(""); setData(null);
    api.nearby(pos.lat, pos.lng, kind, radius).then(setData).catch((e) => { setErr(e.message); last.current = null; });
  }, [pos, kind, radius]);
  if (!pos) return <p className="muted">Share your live location or search a place to see what is close.</p>;
  if (err) return <p className="error" role="alert">{err}</p>;
  if (!data) return <div className="skeleton"><i /><i /><i /></div>;
  const markers = data.items.map((it, i) => ({ id: it.id, lat: it.lat, lng: it.lng, label: i + 1, popup: `<b>${it.name}</b>` }));
  return (
    <div className="nearby">
      {data.demo && <p className="demo">Demo data: these are sample places for testing.</p>}
      {!data.items.length && <p className="muted">Nothing found within this distance in OpenStreetMap. Try a wider search. Map coverage varies from place to place.</p>}
      <div className="nearby-grid">
        <ul className="items">{data.items.map((it) => <Item key={it.id} it={it} women={women} active={active === it.id} onClick={() => setActive(it.id)} />)}</ul>
        <MapView markers={markers} you={pos} activeId={active} onPick={setActive} height={height} label={`Map of ${data.label}`} />
      </div>
    </div>
  );
}
