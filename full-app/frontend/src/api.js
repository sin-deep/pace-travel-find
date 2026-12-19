const TOKEN_KEY = "pace:token";
export const auth = {
  get() { try { return localStorage.getItem(TOKEN_KEY) || ""; } catch { return ""; } },
  set(t) { try { t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY); } catch { /* storage blocked */ } },
};

async function call(path, { method = "GET", body, params } = {}) {
  const qs = params ? "?" + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")).toString() : "";
  const headers = { "Content-Type": "application/json" };
  if (auth.get()) headers.Authorization = `Bearer ${auth.get()}`;
  let res;
  try {
    res = await fetch(`/api${path}${qs}`, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw new Error("Can't reach the server. Start the backend on port 8000 and try again.");
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const err = new Error(typeof d === "string" ? d : "Something went wrong. Check the details and try again.");
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  meta: () => call("/meta"),
  geocode: (q) => call("/geocode", { params: { q } }),
  reverse: (lat, lng) => call("/reverse", { params: { lat, lng } }),
  plan: (body) => call("/plan", { method: "POST", body }),
  guide: (d) => call("/guide", { params: { name: d.name, lat: d.lat, lng: d.lng, cc: d.country_code, state: d.state } }),
  packing: (p) => call("/packing", { params: p }),
  nearby: (lat, lng, kind, radius) => call("/nearby", { params: { lat, lng, kind, radius } }),
  stays: (params) => call("/stays", { params }),
  transport: (cc, lat, lng) => call("/transport", { params: { cc, lat, lng } }),
  signup: (b) => call("/auth/signup", { method: "POST", body: b }),
  login: (b) => call("/auth/login", { method: "POST", body: b }),
  me: () => call("/auth/me"),
  saveSettings: (s) => call("/auth/settings", { method: "PUT", body: s }),
  trips: () => call("/trips"),
  trip: (id) => call(`/trips/${id}`),
  saveTrip: (title, itinerary) => call("/trips", { method: "POST", body: { title, itinerary } }),
  deleteTrip: (id) => call(`/trips/${id}`, { method: "DELETE" }),
};

export const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
