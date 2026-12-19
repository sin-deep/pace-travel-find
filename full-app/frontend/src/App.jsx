import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import PlanForm, { DEFAULT_FORM, toRequest } from "./PlanForm.jsx";
import PlanView from "./PlanView.jsx";
import { AuthModal, SettingsPanel } from "./Dialogs.jsx";
import { NearView, StaysView, TransportView, TripsView, WomenView } from "./Views.jsx";
import { api, auth } from "./api.js";
import { AppCtx, applySettings, loadSettings, storeSettings, useFormat } from "./settings.js";

const NAV = [["plan", "Plan"], ["near", "Near me"], ["women", "Women"], ["stays", "Stays"], ["transport", "Transport"], ["trips", "My trips"]];

export default function App() {
  const [settings, setSettings] = useState(loadSettings);
  const [meta, setMeta] = useState({ interests: [], fx: { INR: 1 }, demo: false });
  const [user, setUser] = useState(null);
  const [view, setView] = useState(() => (location.hash.slice(1) && NAV.some(([k]) => k === location.hash.slice(1)) ? location.hash.slice(1) : "plan"));
  const [form, setForm] = useState(DEFAULT_FORM);
  const [trip, setTrip] = useState(null);
  const [pos, setPos] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [trips, setTrips] = useState([]);
  const [toast, setToast] = useState("");
  const [modal, setModal] = useState(null);
  const [menu, setMenu] = useState(false);
  const [saving, setSaving] = useState(false);
  const syncTimer = useRef();

  const say = useCallback((m) => { setToast(m); setTimeout(() => setToast(""), 2600); }, []);
  useEffect(() => { const h = (e) => say(e.detail); window.addEventListener("pace-toast", h); return () => window.removeEventListener("pace-toast", h); }, [say]);

  // settings: apply, remember, and sync to the account when logged in
  useEffect(() => {
    applySettings(settings);
    storeSettings(settings);
    if (user) { clearTimeout(syncTimer.current); syncTimer.current = setTimeout(() => api.saveSettings(settings).catch(() => {}), 600); }
    if (settings.theme === "system") { const mq = window.matchMedia("(prefers-color-scheme: dark)"); const h = () => applySettings(settings); mq.addEventListener("change", h); return () => mq.removeEventListener("change", h); }
  }, [settings]); // eslint-disable-line

  useEffect(() => {
    api.meta().then(setMeta).catch((e) => setError(e.message));
    if (auth.get()) api.me().then((u) => { setUser(u); if (u.settings && Object.keys(u.settings).length) setSettings((s) => ({ ...s, ...u.settings })); }).catch(() => auth.set(""));
  }, []);
  useEffect(() => { if (user) api.trips().then(setTrips).catch(() => {}); else setTrips([]); }, [user]);
  useEffect(() => { location.hash = view; setMenu(false); window.scrollTo(0, 0); }, [view]);

  const onAuth = ({ token, user: u }) => { auth.set(token); setUser(u); setModal(null); if (u.settings && Object.keys(u.settings).length) setSettings((s) => ({ ...s, ...u.settings })); say(`Hi ${u.name.split(" ")[0]}, you are in.`); };
  const logout = () => { auth.set(""); setUser(null); setTrips([]); say("Logged out."); };

  const plan = async () => {
    setLoading(true); setError("");
    try { const it = await api.plan(toRequest(form)); setTrip(it); setView("plan"); }
    catch (e) { setError(e.message); setTrip(null); } finally { setLoading(false); }
  };
  const save = async () => {
    if (!user) { setModal("login"); return; }
    setSaving(true);
    try {
      const r = trip.request;
      await api.saveTrip(`${r.destination.name}, ${r.duration.value} ${r.duration.unit}`, trip);
      setTrips(await api.trips()); say("Trip saved.");
    } catch (e) { say(e.message); } finally { setSaving(false); }
  };
  const openTrip = async (id) => { try { const t = await api.trip(id); setTrip(t.itinerary); const r = t.itinerary.request; setForm((x) => ({ ...x, dest: r.destination, value: r.duration.value, unit: r.duration.unit, travelers: r.travelers, budget: r.budget, pace: r.pace, mode: r.mode, interests: r.interests, start: r.start_date || "" })); setView("plan"); } catch (e) { say(e.message); } };
  const delTrip = async (id) => { await api.deleteTrip(id).catch((e) => say(e.message)); setTrips(await api.trips().catch(() => [])); };

  const ctx = useMemo(() => ({ settings, rates: meta.fx }), [settings, meta.fx]);
  return (
    <AppCtx.Provider value={ctx}>
      <Shell {...{ settings, setSettings, meta, user, view, setView, form, setForm, trip, pos, setPos, loading, error, trips, toast, modal, setModal, menu, setMenu, saving, plan, save, onAuth, logout, openTrip, delTrip }} />
    </AppCtx.Provider>
  );
}

function Shell(p) {
  const f = useFormat();
  const setDest = (d) => p.setForm({ ...p.form, dest: d });
  return (
    <>
      <header className="nav">
        <button className="brand" onClick={() => p.setView("plan")} aria-label="Pace home">Pace</button>
        <button className="burger" aria-expanded={p.menu} aria-label="Menu" onClick={() => p.setMenu(!p.menu)}><span /><span /><span /></button>
        <nav className={p.menu ? "open" : ""} aria-label="Main">
          {NAV.map(([k, l]) => <button key={k} className={p.view === k ? "on" : ""} aria-current={p.view === k ? "page" : undefined} onClick={() => p.setView(k)}>{l}</button>)}
        </nav>
        <div className="nav-right">
          <button className="ghost" onClick={() => p.setModal("settings")}>Customise</button>
          {p.user ? <><span className="who">{p.user.name.split(" ")[0]}</span><button className="ghost" onClick={p.logout}>Log out</button></> : <><button className="ghost" onClick={() => p.setModal("login")}>Log in</button><button className="solid" onClick={() => p.setModal("signup")}>Sign up</button></>}
        </div>
      </header>

      <main className="page" key={p.view}>
        {p.meta.demo && <p className="demo banner">Demo mode: the server is answering from built-in sample data, not live map data.</p>}
        {p.view === "plan" && (
          <div className="plan-layout">
            <aside className="side"><PlanForm form={p.form} setForm={p.setForm} onSubmit={p.plan} loading={p.loading} interests={p.meta.interests} /></aside>
            <section className="main">
              {p.error && <p className="error" role="alert">{p.error}</p>}
              {p.loading && <div className="skeleton big"><i /><i /><i /><i /></div>}
              {!p.loading && p.trip && <PlanView trip={p.trip} f={f} onSave={p.save} canSave={!!p.user} saving={p.saving} />}
              {!p.loading && !p.trip && !p.error && (
                <div className="hero"><h1>A trip plan that fits inside a real day.</h1>
                  <p>Pick any place in the world, how long you have and who is coming. Pace checks travel time, rest, lunch and opening hours, then shows what it costs.</p>
                  <div className="ruler-art" aria-hidden="true"><span style={{ left: "6%", width: "22%" }} /><span style={{ left: "34%", width: "18%" }} /><span style={{ left: "58%", width: "26%" }} /><i style={{ left: "29%", width: "5%" }} /><i style={{ left: "53%", width: "5%" }} /></div>
                </div>
              )}
            </section>
          </div>
        )}
        {p.view === "near" && <NearView pos={p.pos} setPos={p.setPos} />}
        {p.view === "women" && <WomenView pos={p.pos} setPos={p.setPos} f={f} />}
        {p.view === "stays" && <StaysView dest={p.form.dest} setDest={setDest} form={p.form} setForm={p.setForm} f={f} />}
        {p.view === "transport" && <TransportView dest={p.form.dest} setDest={setDest} />}
        {p.view === "trips" && <TripsView user={p.user} trips={p.trips} onOpen={p.openTrip} onDelete={p.delTrip} onLogin={() => p.setModal("login")} />}
      </main>

      {(p.modal === "login" || p.modal === "signup") && <AuthModal api={api} startMode={p.modal} onClose={() => p.setModal(null)} onAuth={p.onAuth} />}
      {p.modal === "settings" && <SettingsPanel settings={p.settings} onChange={p.setSettings} onClose={() => p.setModal(null)} loggedIn={!!p.user} />}
      {p.toast && <div className="toast" role="status">{p.toast}</div>}
      <footer className="foot">Map data © OpenStreetMap contributors. Local guide text from Wikivoyage (CC BY-SA). Weather from Open-Meteo. Estimates are for planning, not quotes.</footer>
    </>
  );
}
