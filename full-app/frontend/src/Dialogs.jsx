import { useState } from "react";
import { ACCENTS, DEFAULTS } from "./settings.js";

export function AuthModal({ onClose, onAuth, api, startMode = "login" }) {
  const [mode, setMode] = useState(startMode);
  const [f, setF] = useState({ name: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true); setErr("");
    try {
      const r = mode === "signup" ? await api.signup(f) : await api.login({ email: f.email, password: f.password });
      onAuth(r);
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };
  return (
    <div className="overlay" onClick={onClose}>
      <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={submit} aria-labelledby="auth-title">
        <h2 id="auth-title">{mode === "signup" ? "Create your account" : "Welcome back"}</h2>
        <p className="muted">{mode === "signup" ? "Save trips and keep your settings on every device." : "Log in to see your saved trips."}</p>
        {mode === "signup" && <label>Name<input value={f.name} onChange={set("name")} autoComplete="name" required /></label>}
        <label>Email<input type="email" value={f.email} onChange={set("email")} autoComplete="email" required /></label>
        <label>Password<input type="password" value={f.password} onChange={set("password")} minLength={mode === "signup" ? 8 : 1} autoComplete={mode === "signup" ? "new-password" : "current-password"} required /></label>
        {mode === "signup" && <p className="hint">At least 8 characters.</p>}
        {err && <p className="error" role="alert">{err}</p>}
        <button className="primary" disabled={busy}>{busy ? "Please wait..." : mode === "signup" ? "Sign up" : "Log in"}</button>
        <p className="switch">{mode === "signup" ? "Already have an account?" : "New here?"} <button type="button" className="link" onClick={() => { setMode(mode === "signup" ? "login" : "signup"); setErr(""); }}>{mode === "signup" ? "Log in" : "Create an account"}</button></p>
        <button type="button" className="close" onClick={onClose} aria-label="Close">Close</button>
      </form>
    </div>
  );
}

const Seg = ({ value, options, onChange, name }) => (
  <div className="seg-control">
    {options.map(([v, l]) => (
      <label key={v} className={value === v ? "on" : ""}><input type="radio" name={name} checked={value === v} onChange={() => onChange(v)} />{l}</label>
    ))}
  </div>
);

export function SettingsPanel({ settings, onChange, onClose, loggedIn }) {
  const set = (k) => (v) => onChange({ ...settings, [k]: v });
  return (
    <div className="overlay side-sheet" onClick={onClose}>
      <aside className="sheet" onClick={(e) => e.stopPropagation()} aria-label="Customise">
        <div className="sheet-head"><h2>Customise</h2><button className="link" onClick={onClose}>Done</button></div>
        <fieldset><legend>Theme</legend><Seg name="theme" value={settings.theme} onChange={set("theme")} options={[["system", "Auto"], ["light", "Light"], ["dark", "Dark"]]} /></fieldset>
        <fieldset><legend>Accent colour</legend>
          <div className="swatches">{Object.entries(ACCENTS).map(([k, a]) => (
            <button key={k} type="button" className={settings.accent === k ? "on" : ""} style={{ background: a.color }} aria-label={k} aria-pressed={settings.accent === k} onClick={() => set("accent")(k)} />
          ))}</div>
        </fieldset>
        <fieldset><legend>Text size</legend><Seg name="size" value={settings.size} onChange={set("size")} options={[["s", "Small"], ["m", "Medium"], ["l", "Large"]]} /></fieldset>
        <fieldset><legend>Animations</legend><Seg name="motion" value={settings.motion ? "on" : "off"} onChange={(v) => set("motion")(v === "on")} options={[["on", "On"], ["off", "Off"]]} /></fieldset>
        <fieldset><legend>Currency</legend><Seg name="cur" value={settings.currency} onChange={set("currency")} options={[["INR", "Rs INR"], ["USD", "$ USD"], ["EUR", "€ EUR"], ["GBP", "£ GBP"]]} /></fieldset>
        <fieldset><legend>Distance</legend><Seg name="units" value={settings.units} onChange={set("units")} options={[["km", "Kilometres"], ["mi", "Miles"]]} /></fieldset>
        <fieldset><legend>Temperature</legend><Seg name="temp" value={settings.temp} onChange={set("temp")} options={[["C", "°C"], ["F", "°F"]]} /></fieldset>
        <p className="hint">{loggedIn ? "Saved to your account." : "Saved in this browser. Log in to keep it on every device."}</p>
        <button className="link" onClick={() => onChange({ ...DEFAULTS })}>Reset to defaults</button>
      </aside>
    </div>
  );
}
