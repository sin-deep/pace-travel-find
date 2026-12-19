import { useEffect, useRef } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

const icon = (label, cls) => L.divIcon({ className: "", html: `<div class="pin-dot ${cls || ""}">${label ?? ""}</div>`, iconSize: [28, 28], iconAnchor: [14, 14], popupAnchor: [0, -14] });

/** markers: [{id, lat, lng, label, popup, kind}], route: [[lat,lng]], you: {lat,lng,accuracy}, activeId */
export default function MapView({ markers = [], route, you, activeId, onPick, height = 360, fit = true, label = "Map" }) {
  const el = useRef(null);
  const map = useRef(null);
  const layer = useRef(null);
  const youLayer = useRef(null);
  const markerById = useRef({});

  useEffect(() => {
    map.current = L.map(el.current, { zoomControl: true, scrollWheelZoom: false }).setView([20, 0], 2);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "© OpenStreetMap contributors" }).addTo(map.current);
    layer.current = L.layerGroup().addTo(map.current);
    youLayer.current = L.layerGroup().addTo(map.current);
    return () => map.current.remove();
  }, []);

  useEffect(() => {
    layer.current.clearLayers();
    markerById.current = {};
    const pts = [];
    if (route && route.length > 1) L.polyline(route, { color: "#0e8a8c", weight: 3, dashArray: "6 6" }).addTo(layer.current);
    markers.forEach((m) => {
      const mk = L.marker([m.lat, m.lng], { icon: icon(m.label, m.kind), title: m.popup || "" }).addTo(layer.current);
      if (m.popup) mk.bindPopup(m.popup);
      mk.on("click", () => onPick && onPick(m.id));
      markerById.current[m.id] = mk;
      pts.push([m.lat, m.lng]);
    });
    if (you) pts.push([you.lat, you.lng]);
    if (fit && pts.length) map.current.fitBounds(L.latLngBounds(pts).pad(0.25), { maxZoom: 16 });
  }, [markers, route]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    youLayer.current.clearLayers();
    if (!you) return;
    L.circle([you.lat, you.lng], { radius: Math.min(you.accuracy || 30, 500), color: "#2b7de9", fillOpacity: 0.12, weight: 1 }).addTo(youLayer.current);
    L.marker([you.lat, you.lng], { icon: icon("", "you"), title: "You are here" }).addTo(youLayer.current);
    if (!markers.length) map.current.setView([you.lat, you.lng], 15);
  }, [you]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    Object.entries(markerById.current).forEach(([id, mk]) => {
      const node = mk.getElement()?.firstChild;
      if (node) node.classList.toggle("is-active", id === String(activeId));
    });
    const mk = markerById.current[activeId];
    if (mk) map.current.panTo(mk.getLatLng());
  }, [activeId]);

  return <div ref={el} className="map" style={{ height }} role="region" aria-label={label} />;
}
