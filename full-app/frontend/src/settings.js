import { createContext, useContext } from "react";

export const DEFAULTS = { theme: "system", accent: "marigold", size: "m", motion: true, currency: "INR", units: "km", temp: "C" };
export const ACCENTS = {
  marigold: { color: "#f0a202", on: "#17263b" },
  teal: { color: "#0e8a8c", on: "#ffffff" },
  rose: { color: "#d6457a", on: "#ffffff" },
  violet: { color: "#7a5af8", on: "#ffffff" },
  green: { color: "#2f9e5b", on: "#ffffff" },
};
const KEY = "pace:settings";

export function loadSettings() {
  try { return { ...DEFAULTS, ...JSON.parse(localStorage.getItem(KEY) || "{}") }; } catch { return { ...DEFAULTS }; }
}
export function storeSettings(s) {
  try { localStorage.setItem(KEY, JSON.stringify(s)); } catch { /* storage blocked */ }
}
export function resolveTheme(s) {
  if (s.theme !== "system") return s.theme;
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
export function applySettings(s) {
  const r = document.documentElement;
  r.dataset.theme = resolveTheme(s);
  r.dataset.motion = s.motion ? "on" : "off";
  const a = ACCENTS[s.accent] || ACCENTS.marigold;
  r.style.setProperty("--accent", a.color);
  r.style.setProperty("--on-accent", a.on);
  r.style.fontSize = { s: "15px", m: "16px", l: "18px" }[s.size] || "16px";
}

/* money, distance and temperature follow the user's settings */
export const AppCtx = createContext({ settings: DEFAULTS, rates: { INR: 1 } });
export const useApp = () => useContext(AppCtx);

export function useFormat() {
  const { settings, rates } = useApp();
  const rate = rates[settings.currency] || 1;
  const nf = new Intl.NumberFormat(settings.currency === "INR" ? "en-IN" : "en", { style: "currency", currency: settings.currency, maximumFractionDigits: rate < 1 || rate > 20 ? 0 : 0 });
  return {
    money: (inr) => nf.format((inr || 0) / rate),
    dist: (km) => (settings.units === "mi" ? `${(km * 0.621371).toFixed(1)} mi` : `${km} km`),
    distM: (m) => (settings.units === "mi" ? (m * 3.28084 < 1000 ? `${Math.round(m * 3.28084)} ft` : `${(m / 1609.34).toFixed(1)} mi`) : m < 1000 ? `${m} m` : `${(m / 1000).toFixed(1)} km`),
    temp: (c) => (c == null ? "-" : settings.temp === "F" ? `${Math.round(c * 1.8 + 32)}°F` : `${Math.round(c)}°C`),
  };
}
