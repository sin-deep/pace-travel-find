import { useEffect, useMemo, useState } from "react";
import DayRuler from "./DayRuler.jsx";
import MapView from "./MapView.jsx";
import { api, hhmm } from "./api.js";
import { useFormat } from "./settings.js";

const PACE_END = { relaxed: 18 * 60, balanced: 19 * 60, packed: 20 * 60 + 30 };

function useCount(target) {
  const [v, setV] = useState(target);
  useEffect(() => {
    if (document.documentElement.dataset.motion === "off") { setV(target); return; }
    let raf, t0;
    const from = 0;
    const step = (t) => { t0 = t0 || t; const p = Math.min(1, (t - t0) / 700); setV(Math.round(from + (target - from) * (1 - (1 - p) ** 3))); if (p < 1) raf = requestAnimationFrame(step); };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [target]);
  return v;
}

function Day({ day, pace, tripKey, f }) {
  const [active, setActive] = useState(null);
  const [checked, setChecked] = useState(() => { try { return JSON.parse(localStorage.getItem("pace:checks") || "{}"); } catch { return {}; } });
  const flip = (k) => setChecked((c) => { const n = { ...c, [k]: !c[k] }; try { localStorage.setItem("pace:checks", JSON.stringify(n)); } catch { /* blocked */ } return n; });
  const label = day.date ? new Date(day.date + "T00:00").toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "short" }) : `Day ${day.day}`;
  const m = day.metrics;
  const markers = useMemo(() => day.stops.map((s, i) => ({ id: s.place.id, lat: s.place.lat, lng: s.place.lng, label: i + 1, popup: `<b>${s.place.name}</b><br>${hhmm(s.start)} to ${hhmm(s.depart)}` })), [day]);
  const route = useMemo(() => day.stops.map((s) => [s.place.lat, s.place.lng]), [day]);

  if (day.kind !== "active") {
    return <section className="day"><h3>{label}</h3><p className="rest-card"><b>{day.kind === "rest" ? "Rest day" : "Free day"}</b>{day.hint}</p></section>;
  }
  return (
    <section className="day">
      <header className="day-head"><h3>{label}</h3>
        <p className="metrics"><b>{m.feasibility}</b>/100 doable · {hhmm(m.day_start)} to {hhmm(m.day_end)} · {Math.round(m.transit_ratio * 100)}% travelling · {m.buffer_min} min rest</p></header>
      <DayRuler day={{ ...day, metrics: { ...m, day_start: m.day_start, day_end: m.day_end } }} limit={PACE_END[pace]} active={active} onPick={setActive} />
      {day.warnings.length > 0 && <ul className="warnings">{day.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
      <div className="day-body">
        <ol className="stops">
          {day.stops.map((s, i) => {
            const k = `${tripKey}|${day.day}|${s.place.id}`;
            const nx = day.stops[i + 1];
            return (
              <li key={s.place.id} className={`s ${active === s.place.id ? "is-active" : ""}`} style={{ "--i": i }} onClick={() => setActive(s.place.id)}>
                {s.leg_before && <p className="leg">{s.leg_before.minutes} min · {f.dist(s.leg_before.km)} · about {f.money(s.leg_before.cost)}</p>}
                <label className="stop">
                  <input type="checkbox" checked={!!checked[k]} onChange={() => flip(k)} />
                  <span className="time">{hhmm(s.start)}</span>
                  <span className="what">
                    <strong>{i + 1}. {s.place.name}</strong>
                    <em>{s.place.duration} min · {s.place.ticket || (s.place.cost ? f.money(s.place.cost) : "Free")} · {s.place.indoor ? "indoors" : "outdoors"}</em>
                    {s.place.note && <small>{s.place.note}</small>}
                    {!s.place.hours_known && <small className="flag">Hours unverified, check before you go.</small>}
                  </span>
                </label>
                {day.lunch && nx && day.lunch.start >= s.depart && day.lunch.start < nx.arrive && <p className="leg lunch-row">Lunch break around {hhmm(day.lunch.start)}</p>}
              </li>
            );
          })}
        </ol>
        <MapView markers={markers} route={route} activeId={active} onPick={setActive} height={300} label={`Map of day ${day.day}`} />
      </div>
    </section>
  );
}

function Itinerary({ trip, f }) {
  const [i, setI] = useState(0);
  useEffect(() => setI(0), [trip]);
  const d = trip.days[Math.min(i, trip.days.length - 1)];
  const key = `${trip.request.destination.name}|${trip.request.start_date}|${trip.request.duration.value}${trip.request.duration.unit}`;
  return (
    <>
      <div className="day-tabs" role="tablist" aria-label="Days">
        {trip.days.map((x, n) => (
          <button key={x.day} role="tab" aria-selected={n === i} className={`${n === i ? "on" : ""} ${x.kind}`} onClick={() => setI(n)}>
            {x.day}<span className={`dot ${x.kind !== "active" ? "rest" : x.metrics.feasibility >= 85 ? "ok" : x.metrics.feasibility >= 60 ? "mid" : "bad"}`} />
          </button>
        ))}
      </div>
      <div className="day-nav"><button className="link" disabled={i === 0} onClick={() => setI(i - 1)}>Previous day</button><button className="link" disabled={i >= trip.days.length - 1} onClick={() => setI(i + 1)}>Next day</button></div>
      <div key={i} className="fade"><Day day={d} pace={trip.request.pace} tripKey={key} f={f} /></div>
      {trip.dropped.length > 0 && <section className="panel"><h3>Left out, and why</h3><ul className="plain">{trip.dropped.map((x) => <li key={x.place.id}><b>{x.place.name}.</b> {x.reason}</li>)}</ul></section>}
      {trip.rain_plan.length > 0 && <section className="panel"><h3>If it rains</h3><ul className="plain swaps">{trip.rain_plan.map((r) => <li key={r.outdoor_id}><span>Day {r.day}: skip {r.outdoor_name}</span><span>go to <b>{r.alternative.name}</b> ({f.dist(r.extra_km)} away, {r.alternative.duration} min)</span></li>)}</ul></section>}
    </>
  );
}

function Costs({ trip, f }) {
  const b = trip.budget;
  const total = useCount(b.total);
  const cols = ["var(--ink)", "var(--accent)", "var(--teal)", "var(--ink-3)", "#7a5af8", "#d6457a"];
  const mx = Math.max(b.total, b.budget);
  const over = b.over_by > 0;
  return (
    <section className="costs">
      <div className="total-line"><span className={`big ${over ? "over" : ""}`}>{f.money(total)}</span><span>estimated for {trip.request.travelers} {trip.request.travelers === 1 ? "traveller" : "travellers"} and {trip.days.length} days</span></div>
      <p className="muted">Likely range {f.money(b.low)} to {f.money(b.high)} · about {f.money(b.per_person)} each · {f.money(b.per_day)} a day · {b.tier}</p>
      <div className="bar" role="img" aria-label={`Estimated ${f.money(b.total)} against a budget of ${f.money(b.budget)}`}>
        {b.lines.map((l, i) => <span key={l.key} style={{ width: `${(l.total / mx) * 100}%`, background: cols[i] }} title={`${l.label} ${f.money(l.total)}`} />)}
        <i className="cap" style={{ left: `${(b.budget / mx) * 100}%` }} title="Your budget" />
      </div>
      <p className={`budget-line ${over ? "over" : ""}`}>{over ? `${f.money(b.over_by)} over your ${f.money(b.budget)} budget` : `${f.money(b.budget - b.total)} left of your ${f.money(b.budget)} budget`}</p>
      <table className="lines"><tbody>
        {b.lines.map((l, i) => (
          <tr key={l.key}><td><i style={{ background: cols[i] }} />{l.label}<small>{l.note}</small></td><td>{f.money(l.total)}<small>{f.money(l.per_person)} each</small></td></tr>
        ))}
      </tbody></table>
      <ul className="plain">{b.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>
    </section>
  );
}

function GuideTab({ dest, f, onCountry }) {
  const [g, setG] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    setG(null); setErr("");
    api.guide(dest).then((r) => { setG(r); }).catch((e) => setErr(e.message));
  }, [dest]);
  if (err) return <p className="error">{err}</p>;
  if (!g) return <div className="skeleton"><i /><i /><i /></div>;
  const S = g.sections;
  const order = [["About", "About"], ["Eat", "Local food"], ["Drink", "Drinks"], ["Buy", "Markets and shopping"], ["Respect", "Culture and manners"], ["Get around", "Getting around"], ["Stay safe", "Stay safe"], ["Stay healthy", "Health"], ["Connect", "SIM and internet"]];
  return (
    <section className="guide">
      {g.demo && <p className="demo">Demo data. Text below is a sample, not live.</p>}
      {g.weather && (
        <div className="weather">
          <p><b>Now {f.temp(g.weather.now.temp)}</b> {g.weather.now.text}</p>
          <div className="wx">{g.weather.days.map((d) => <div key={d.date}><small>{new Date(d.date + "T00:00").toLocaleDateString("en", { weekday: "short" })}</small><b>{f.temp(d.max)}</b><span>{f.temp(d.min)}</span><small>{d.rain_pct ?? 0}% rain</small></div>)}</div>
        </div>
      )}
      {g.country?.name && <p className="facts"><b>{g.country.name}</b> · Currency {g.country.currency} · Languages {g.country.languages} · Dial {g.country.calling_code}</p>}
      {order.filter(([k]) => S[k]).map(([k, label], i) => (
        <details key={k} open={i < 3}><summary>{label}</summary><p className="prose">{S[k]}</p></details>
      ))}
      {!Object.keys(S).length && <p className="muted">No local travel guide found for this exact name. {g.notes?.join(" ")}</p>}
      <p className="hint">Source: {g.source}. Check details locally, they can be out of date.</p>
    </section>
  );
}

function PackTab({ trip, f }) {
  const cats = [...new Set(trip.days.flatMap((d) => d.stops.map((s) => s.place.category)))];
  const d = trip.request.destination;
  const [women, setWomen] = useState(false);
  const [lists, setLists] = useState(null);
  const [ticks, setTicks] = useState(() => { try { return JSON.parse(localStorage.getItem("pace:pack") || "{}"); } catch { return {}; } });
  useEffect(() => { api.packing({ lat: d.lat, lng: d.lng, categories: cats.join(","), women, days: trip.days.length }).then(setLists).catch(() => setLists({})); }, [women, trip]); // eslint-disable-line
  const flip = (k) => setTicks((t) => { const n = { ...t, [k]: !t[k] }; try { localStorage.setItem("pace:pack", JSON.stringify(n)); } catch { /* blocked */ } return n; });
  const paid = trip.days.flatMap((x) => x.stops.map((s) => ({ ...s.place, day: x.day }))).filter((p) => p.cost > 0);
  return (
    <section className="pack">
      <label className="switch-row"><input type="checkbox" checked={women} onChange={(e) => setWomen(e.target.checked)} /> Include the list for women travellers</label>
      <p className="muted">Built from the weather forecast and the kinds of places in your plan. Day bag items go with you, the rest stay at the hotel.</p>
      {lists ? Object.entries(lists).map(([title, items]) => (
        <div key={title} className="pack-group"><h4>{title}</h4><ul>{items.map((it) => <li key={it}><label><input type="checkbox" checked={!!ticks[title + it]} onChange={() => flip(title + it)} /> {it}</label></li>)}</ul></div>
      )) : <div className="skeleton"><i /><i /></div>}
      <div className="pack-group"><h4>Tickets to sort out</h4>
        {paid.length ? <table className="lines"><tbody>{paid.map((p) => <tr key={p.id + p.day}><td>Day {p.day}: {p.name}<small>{p.priority >= 4 ? "Popular, buy or reserve online if you can." : "Usually bought at the gate."}</small></td><td>{p.ticket || f.money(p.cost)}{p.website && <small><a href={p.website} target="_blank" rel="noreferrer">Website</a></small>}</td></tr>)}</tbody></table> : <p className="muted">No paid entries in this plan.</p>}
        <p className="hint">Carry digital copies offline plus a small amount of cash for gate tickets.</p>
      </div>
    </section>
  );
}

export default function PlanView({ trip, f, onSave, canSave, saving }) {
  const [tab, setTab] = useState("plan");
  useEffect(() => setTab("plan"), [trip]);
  const copy = async () => {
    const text = trip.days.map((d) => `Day ${d.day}${d.date ? ` (${d.date})` : ""}${d.kind !== "active" ? ` - ${d.kind} day` : ""}\n` + d.stops.map((s) => `[ ] ${hhmm(s.start)}  ${s.place.name}`).join("\n")).join("\n\n");
    try { await navigator.clipboard.writeText(text); alert_toast("Checklist copied"); } catch { alert_toast("Copy is blocked in this browser"); }
  };
  const r = trip.request, d = r.destination;
  return (
    <div className="results">
      <div className="trip-head">
        <div><h2>{d.name}, {r.duration.value} {r.duration.unit === "days" && r.duration.value === 1 ? "day" : r.duration.unit}</h2><p className="muted">{d.country ? `${d.country} · ` : ""}{trip.source}</p></div>
        <div className="actions"><button onClick={onSave} disabled={saving}>{canSave ? "Save trip" : "Log in to save"}</button><button onClick={copy}>Copy checklist</button></div>
      </div>
      {trip.demo && <p className="demo">Demo data: places and prices are samples used for testing, not live results.</p>}
      <ul className="notes">{trip.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      <div className="tabs" role="tablist">
        {[["plan", "Itinerary"], ["costs", "Costs"], ["guide", "Local guide"], ["pack", "Pack and tickets"]].map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}
      </div>
      <div key={tab} className="fade">
        {tab === "plan" && <Itinerary trip={trip} f={f} />}
        {tab === "costs" && <Costs trip={trip} f={f} />}
        {tab === "guide" && <GuideTab dest={{ ...d, state: "" }} f={f} />}
        {tab === "pack" && <PackTab trip={trip} f={f} />}
      </div>
    </div>
  );
}

function alert_toast(msg) { window.dispatchEvent(new CustomEvent("pace-toast", { detail: msg })); }
