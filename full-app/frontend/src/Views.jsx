import { useEffect, useState } from "react";
import DestinationSearch from "./DestinationSearch.jsx";
import { StayFields } from "./PlanForm.jsx";
import { LocationBar, NearbyPanel } from "./Where.jsx";
import { api } from "./api.js";
import { useFormat } from "./settings.js";

const KINDS = [["explore", "Go and see"], ["eat", "Eat"], ["rest", "Rest"], ["market", "Markets"], ["atm", "ATM"], ["transport", "Transport"]];

export function NearView({ pos, setPos }) {
  const [kind, setKind] = useState("explore");
  const [radius, setRadius] = useState("");
  const f = useFormat();
  return (
    <div className="view">
      <h2>Near me</h2>
      <p className="muted">See what is close right now. Turn on live location and the list and map follow you.</p>
      <LocationBar pos={pos} setPos={setPos} />
      <div className="kinds" role="tablist">{KINDS.map(([k, l]) => <button key={k} role="tab" aria-selected={kind === k} className={kind === k ? "on" : ""} onClick={() => setKind(k)}>{l}</button>)}</div>
      <label className="inline">Search within
        <select value={radius} onChange={(e) => setRadius(e.target.value ? +e.target.value : "")}><option value="">Default for this kind</option><option value="500">{f.distM(500)}</option><option value="1000">{f.distM(1000)}</option><option value="3000">{f.distM(3000)}</option><option value="6000">{f.distM(6000)}</option></select></label>
      <NearbyPanel pos={pos} kind={kind} radius={radius || undefined} height={420} />
    </div>
  );
}

const WOMEN_KINDS = [["toilets", "Washrooms"], ["pharmacy", "Pharmacies and clinics"], ["market", "Supermarkets and shops"], ["help", "Police and hospitals"]];

export function WomenView({ pos, setPos, f }) {
  const [kind, setKind] = useState("toilets");
  const [place, setPlace] = useState(null);
  const [g, setG] = useState(null);
  const [pack, setPack] = useState(null);
  const [copied, setCopied] = useState("");
  useEffect(() => {
    if (!pos) return;
    api.reverse(pos.lat, pos.lng).then((r) => { setPlace(r); return api.guide({ name: r.name || pos.label, lat: pos.lat, lng: pos.lng, country_code: r.country_code, state: r.state }); }).then(setG).catch(() => {});
  }, [pos ? Math.round(pos.lat * 20) : 0, pos ? Math.round(pos.lng * 20) : 0]); // eslint-disable-line
  useEffect(() => { if (pos) api.packing({ lat: pos.lat, lng: pos.lng, categories: "", women: true, days: 1 }).then((p) => setPack(p["For women travellers"])).catch(() => {}); }, [pos ? Math.round(pos.lat) : 0]); // eslint-disable-line
  const share = async () => {
    const link = `https://www.openstreetmap.org/?mlat=${pos.lat}&mlon=${pos.lng}#map=17/${pos.lat}/${pos.lng}`;
    const text = `I am here: ${link}`;
    try {
      if (navigator.share) await navigator.share({ title: "My location", text });
      else { await navigator.clipboard.writeText(text); setCopied("Location link copied. Send it to someone you trust."); }
    } catch { setCopied("Could not share. Copy this link: " + link); }
  };
  const em = g?.emergency;
  return (
    <div className="view">
      <h2>Women's safety and comfort</h2>
      <p className="muted">Washrooms, pharmacies and help points near you, plus what to know and carry. Map data is volunteer-made, so call ahead for opening hours.</p>
      <LocationBar pos={pos} setPos={setPos} />
      {pos && <button className="share" onClick={share}>Share my location with someone I trust</button>}
      {copied && <p className="hint">{copied}</p>}
      <div className="kinds" role="tablist">{WOMEN_KINDS.map(([k, l]) => <button key={k} role="tab" aria-selected={kind === k} className={kind === k ? "on" : ""} onClick={() => setKind(k)}>{l}</button>)}</div>
      {kind === "pharmacy" && <p className="hint">Pharmacies, chemists and supermarkets usually stock sanitary pads. Call before you walk far.</p>}
      {kind === "toilets" && <p className="hint">Tags show women's, unisex or unknown. Look at the sign on arrival. Many malls, cafes and hotels let you use their washroom.</p>}
      <NearbyPanel pos={pos} kind={kind} women height={360} />

      {em && (
        <section className="panel"><h3>Emergency numbers{place?.country ? ` in ${place.country}` : ""}</h3>
          <dl className="numbers">{Object.entries(em).map(([k, v]) => <div key={k}><dt>{k === "all" ? "Emergency" : k[0].toUpperCase() + k.slice(1)}</dt><dd><a href={`tel:${String(v).replace(/[^\d+]/g, "").slice(0, 6)}`}>{v}</a></dd></div>)}</dl>
          <p className="hint">Save these in your phone before you go. Confirm them for your destination.</p></section>
      )}
      {g && (
        <section className="panel"><h3>Theft, robbery and safety here</h3>
          {g.safety_notes.length > 0 ? <ul className="plain">{g.safety_notes.map((n) => <li key={n.topic}><b>{n.topic[0].toUpperCase() + n.topic.slice(1)}.</b> {n.sentence}</li>)}</ul> : <p className="muted">The local travel guide has no specific warnings for this place. That does not mean there are no risks.</p>}
          {g.sections["Stay safe"] && <details><summary>Full safety notes from the local guide</summary><p className="prose">{g.sections["Stay safe"]}</p></details>}
          <p className="hint">These come from a travel guide written by travellers, not crime statistics. For official advice check:</p>
          <ul className="plain">{g.advisories.map((a) => <li key={a.url}><a href={a.url} target="_blank" rel="noreferrer">{a.name}</a></li>)}</ul>
        </section>
      )}
      <section className="panel"><h3>Habits that help</h3>
        <ul className="plain"><li>Book stays with recent reviews from women travellers, and a staffed front desk.</li><li>Arrive in daylight, and plan how you will get back before you go out at night.</li><li>Use licensed taxis or app rides and share the trip details with someone.</li><li>Keep your phone charged, carry a power bank, and download an offline map.</li><li>Split cash and cards between two places. Leave the passport in the room safe, carry a photo of it.</li><li>Dress for the place. A light scarf is useful at religious sites.</li></ul></section>
      {pack && <section className="panel"><h3>What to carry</h3><ul className="plain">{pack.map((x) => <li key={x}>{x}</li>)}</ul></section>}
    </div>
  );
}

export function StaysView({ dest, setDest, form, setForm, f }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const s = form.stay;
  useEffect(() => {
    if (!dest) return;
    setErr("");
    const t = setTimeout(() => api.stays({ name: dest.name, lat: dest.lat, lng: dest.lng, cc: dest.country_code, tier: s.tier, min_price: +s.min || 0, max_price: +s.max || 0, ac: s.ac, kind: s.kind, checkin: form.start || undefined, checkout: form.start ? new Date(new Date(form.start).getTime() + (+form.value || 1) * (form.unit === "weeks" ? 7 : form.unit === "months" ? 30 : 1) * 864e5).toISOString().slice(0, 10) : undefined, adults: form.travelers, rooms: Math.ceil(form.travelers / 2) }).then(setD).catch((e) => setErr(e.message)), 350);
    return () => clearTimeout(t);
  }, [dest, s.tier, s.min, s.max, s.ac, s.kind, form.start, form.travelers, form.value, form.unit]); // eslint-disable-line
  const levels = d?.prices.levels;
  const top = levels ? Math.max(...Object.values(levels), +s.max || 0) : 1;
  const NAMES = { dorm: "Dorm bed", budget: "Budget room", mid: "Mid-range", comfort: "Comfort", luxury: "Luxury" };
  return (
    <div className="view">
      <h2>Rooms and stays</h2>
      <p className="muted">Set your price range per night. You will see where it falls for this country, places to stay nearby, and where to check live rates.</p>
      <div className="two-col">
        <div className="form"><DestinationSearch value={dest} onPick={setDest} showTry={false} /><StayFields stay={s} onChange={(stay) => setForm({ ...form, stay })} /></div>
        <div>
          {err && <p className="error">{err}</p>}
          {!dest && <p className="muted">Choose a place to see stays.</p>}
          {levels && (
            <section className="panel"><h3>Typical price per night</h3>
              <ul className="levels">{Object.entries(levels).map(([k, v]) => (
                <li key={k} className={d.prices.fits.includes(k) ? "fits" : ""}><span>{NAMES[k]}{k === "dorm" ? " (per bed)" : ""}</span><div className="lv"><i style={{ width: `${(v / top) * 100}%` }} /></div><b>{f.money(v)}</b></li>
              ))}</ul>
              {(+s.min || +s.max) ? <p className="hint">Your range {s.min ? f.money(+s.min) : "any"} to {s.max ? f.money(+s.max) : "any"}{d.prices.fits.length ? ` matches ${d.prices.fits.map((x) => NAMES[x].toLowerCase()).join(", ")}.` : " is outside the usual levels here. Prices may be unrealistic."}</p> : null}
              <p className="hint">{d.prices.note}</p></section>
          )}
          {d && <section className="panel"><h3>Check live rates and availability</h3><ul className="plain">{d.links.map((l) => <li key={l.name}><a href={l.url} target="_blank" rel="noreferrer">{l.name}</a> · {l.note}</li>)}</ul></section>}
          {d && <section className="panel"><h3>Ask before you book</h3><ul className="plain"><li>Is the room AC or non-AC, and is the AC included in the price?</li><li>Is the bathroom private? Is there hot water all day?</li><li>Is there a safe or a locker, and a 24 hour front desk?</li><li>How far is it from the places in your plan, and is the road lit at night?</li><li>For long stays, ask for a weekly or monthly rate.</li></ul></section>}
        </div>
      </div>
      {d && (
        <section className="panel"><h3>Places to stay near {dest.name}</h3>
          {d.demo && <p className="demo">Demo data: sample places.</p>}
          {d.error && <p className="error">{d.error}</p>}
          {!d.places.length && !d.error && <p className="muted">No stays are tagged on the map here. Use the booking links above.</p>}
          <ul className="items cols">{d.places.map((p) => (
            <li key={p.id} className="item"><div className="item-top"><b>{p.name}</b><span>{f.distM(p.distance_m)}</span></div>
              <p className="muted">{p.type}{p.stars ? ` · ${p.stars} stars` : ""} · AC {p.ac === true ? "yes" : p.ac === false ? "no" : "not listed"} · Wi-Fi {p.wifi ? "yes" : "not listed"}</p>
              <p className="links"><a href={`https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`} target="_blank" rel="noreferrer">Directions</a>{p.phone && <a href={`tel:${p.phone.replace(/\s/g, "")}`}>Call {p.phone}</a>}{p.website && <a href={p.website} target="_blank" rel="noreferrer">Website</a>}</p></li>
          ))}</ul>
          <p className="hint">Prices are not in map data. Ask the stay directly or use the links.</p>
        </section>
      )}
    </div>
  );
}

export function TransportView({ dest, setDest }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const f = useFormat();
  useEffect(() => { if (dest) { setD(null); setErr(""); api.transport(dest.country_code, dest.lat, dest.lng).then(setD).catch((e) => setErr(e.message)); } }, [dest]);
  return (
    <div className="view">
      <h2>Getting there and around</h2>
      <p className="muted">Official sites and contacts for trains, buses, flights and rides. Confirm numbers and fares on the official site.</p>
      <DestinationSearch value={dest} onPick={setDest} showTry={false} />
      {err && <p className="error">{err}</p>}
      {d && (
        <>
          <section className="panel"><h3>Book and compare</h3>
            <ul className="items cols">{d.options.map((o) => (
              <li key={o.name} className="item"><div className="item-top"><b>{o.name}</b><span>{o.kind}</span></div><p className="muted">{o.note}</p>
                <p className="links"><a href={o.website} target="_blank" rel="noreferrer">Website</a>{o.phone && <a href={`tel:${o.phone}`}>Call {o.phone}</a>}{o.email && <a href={`mailto:${o.email}`}>{o.email}</a>}</p></li>
            ))}</ul></section>
          <section className="panel"><h3>Emergency numbers</h3><dl className="numbers">{Object.entries(d.emergency).map(([k, v]) => <div key={k}><dt>{k === "all" ? "Emergency" : k[0].toUpperCase() + k.slice(1)}</dt><dd>{v}</dd></div>)}</dl></section>
          <section className="panel"><h3>Stations and stands near {dest.name}</h3>
            {!d.nearby.length ? <p className="muted">None found on the map within 6 km.</p> : <ul className="items cols">{d.nearby.map((n) => (
              <li key={n.id} className="item"><div className="item-top"><b>{n.name}</b><span>{f.distM(n.distance_m)}</span></div><p className="muted">{n.type}</p>
                <p className="links"><a href={`https://www.google.com/maps/dir/?api=1&destination=${n.lat},${n.lng}`} target="_blank" rel="noreferrer">Directions</a>{n.phone && <a href={`tel:${n.phone.replace(/\s/g, "")}`}>Call {n.phone}</a>}{n.website && <a href={n.website} target="_blank" rel="noreferrer">Website</a>}{n.email && <a href={`mailto:${n.email}`}>{n.email}</a>}</p></li>
            ))}</ul>}</section>
        </>
      )}
      {!dest && <p className="muted">Choose a place to see options.</p>}
    </div>
  );
}

export function TripsView({ user, trips, onOpen, onDelete, onLogin }) {
  if (!user) return <div className="view"><h2>My trips</h2><p className="muted">Log in to see the trips you saved.</p><button className="primary" onClick={onLogin}>Log in or sign up</button></div>;
  return (
    <div className="view"><h2>My trips</h2>
      {!trips.length ? <p className="muted">No saved trips yet. Plan one and choose Save trip.</p> : (
        <ul className="items cols">{trips.map((t) => (
          <li key={t.id} className="item"><div className="item-top"><b>{t.title}</b><span>{t.created_at.slice(0, 10)}</span></div>
            <p className="links"><button className="link" onClick={() => onOpen(t.id)}>Open</button><button className="link danger" onClick={() => onDelete(t.id)}>Delete</button></p></li>
        ))}</ul>
      )}
    </div>
  );
}
