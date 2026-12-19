import DestinationSearch from "./DestinationSearch.jsx";

export const INTEREST_LABEL = { heritage: "Heritage", culture: "Museums and culture", food: "Food", nature: "Nature and parks", beach: "Beaches", mountain: "Mountains and views", spiritual: "Temples and churches", shopping: "Markets and shopping" };
const PACES = [["relaxed", "Relaxed", "3 stops a day, long rests"], ["balanced", "Balanced", "4 stops a day"], ["packed", "Packed", "up to 6 stops a day"]];
const MODES = [["cab", "Cab"], ["transit", "Public transport"], ["walk", "Walking"]];
export const AMENITIES = [["wifi", "Wi-Fi"], ["breakfast", "Breakfast"], ["kitchen", "Kitchen"], ["private_bathroom", "Private bathroom"], ["women_only", "Women-only dorm"], ["pool", "Pool"]];

export const DEFAULT_FORM = { dest: null, value: 3, unit: "days", travelers: 2, budget: 30000, start: "", pace: "balanced", mode: "cab", interests: ["heritage", "food"],
  stay: { tier: "mid", min: "", max: "", ac: "any", kind: "any", amenities: [] } };

export function toRequest(f) {
  const d = f.dest;
  return {
    destination: { name: d.name, lat: d.lat, lng: d.lng, country: d.country || "", country_code: d.country_code || "", kind: d.kind || "city", radius_km: d.radius_km || 10 },
    duration: { value: +f.value, unit: f.unit }, budget: +f.budget, travelers: +f.travelers, pace: f.pace, mode: f.mode, interests: f.interests, start_date: f.start || null,
    stay: { tier: f.stay.tier, min_price: +f.stay.min || 0, max_price: +f.stay.max || 0, ac: f.stay.ac, kind: f.stay.kind, amenities: f.stay.amenities },
  };
}

const Seg = ({ value, options, onChange, name }) => (
  <div className="seg-control">{options.map(([v, l, h]) => (
    <label key={v} className={value === v ? "on" : ""} title={h}><input type="radio" name={name} checked={value === v} onChange={() => onChange(v)} />{l}</label>
  ))}</div>
);

export function StayFields({ stay, onChange }) {
  const set = (k) => (e) => onChange({ ...stay, [k]: e.target.value });
  const toggle = (a) => onChange({ ...stay, amenities: stay.amenities.includes(a) ? stay.amenities.filter((x) => x !== a) : [...stay.amenities, a] });
  return (
    <>
      <div className="row">
        <label>Room price from (Rs / night)<input type="number" min="0" step="250" value={stay.min} onChange={set("min")} placeholder="1000" /></label>
        <label>Up to (Rs / night)<input type="number" min="0" step="250" value={stay.max} onChange={set("max")} placeholder="5000" /></label>
      </div>
      <div className="row">
        <label>Cooling<select value={stay.ac} onChange={set("ac")}><option value="any">AC or non-AC</option><option value="ac">AC only</option><option value="non_ac">Non-AC only</option></select></label>
        <label>Type<select value={stay.kind} onChange={set("kind")}><option value="any">Any</option><option value="dorm">Dorm bed</option><option value="room">Private room</option><option value="hotel">Hotel</option><option value="homestay">Homestay</option><option value="apartment">Apartment</option></select></label>
      </div>
      <label>If no price range, use level<select value={stay.tier} onChange={set("tier")}><option value="dorm">Dorm bed</option><option value="budget">Budget room</option><option value="mid">Mid-range</option><option value="comfort">Comfort</option><option value="luxury">Luxury</option></select></label>
      <div className="chips">{AMENITIES.map(([k, l]) => <button type="button" key={k} aria-pressed={stay.amenities.includes(k)} className={stay.amenities.includes(k) ? "on" : ""} onClick={() => toggle(k)}>{l}</button>)}</div>
    </>
  );
}

export default function PlanForm({ form, setForm, onSubmit, loading, interests }) {
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const toggle = (i) => setForm({ ...form, interests: form.interests.includes(i) ? form.interests.filter((x) => x !== i) : [...form.interests, i] });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); onSubmit(); }}>
      <DestinationSearch value={form.dest} onPick={(d) => setForm({ ...form, dest: d })} />
      <div className="row">
        <label>How long<input type="number" min="1" max="90" value={form.value} onChange={set("value")} required /></label>
        <label>Unit<select value={form.unit} onChange={set("unit")}><option value="days">Days</option><option value="weeks">Weeks</option><option value="months">Months</option></select></label>
      </div>
      <div className="row">
        <label>Travellers<input type="number" min="1" max="30" value={form.travelers} onChange={set("travelers")} required /></label>
        <label>Start date<input type="date" value={form.start} onChange={set("start")} /></label>
      </div>
      <label>Total budget (Rs, whole group)<input type="number" min="1000" step="500" value={form.budget} onChange={set("budget")} required /></label>
      <fieldset><legend>Pace</legend><Seg name="pace" value={form.pace} options={PACES} onChange={(v) => setForm({ ...form, pace: v })} /><p className="hint">{PACES.find((p) => p[0] === form.pace)[2]}</p></fieldset>
      <fieldset><legend>Getting around</legend><Seg name="mode" value={form.mode} options={MODES} onChange={(v) => setForm({ ...form, mode: v })} /></fieldset>
      <fieldset><legend>What do you want more of?</legend>
        <div className="chips">{interests.map((i) => <button type="button" key={i} aria-pressed={form.interests.includes(i)} className={form.interests.includes(i) ? "on" : ""} onClick={() => toggle(i)}>{INTEREST_LABEL[i] || i}</button>)}</div>
      </fieldset>
      <details className="stay-box"><summary>Where you will stay</summary><div className="form-in"><StayFields stay={form.stay} onChange={(stay) => setForm({ ...form, stay })} /></div></details>
      <button className="primary" type="submit" disabled={loading || !form.dest}>{loading ? "Planning..." : form.dest ? "Plan my trip" : "Choose a place first"}</button>
    </form>
  );
}
