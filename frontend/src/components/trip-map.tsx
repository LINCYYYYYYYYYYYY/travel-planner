"use client";

import { useEffect, useRef } from "react";
import type { Stop } from "@/lib/api";

export function TripMap({ stops }: { stops: Stop[] }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    let remove: (() => void) | undefined;
    // Leaflet touches `window` on import, so load it only in the browser.
    void import("leaflet").then(({ default: L }) => {
      if (cancelled || !ref.current) return;
      const map = L.map(ref.current).setView([20.6, 78.9], 4);
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors",
      }).addTo(map);
      stops.forEach((stop, index) => {
        const label = document.createElement("span");
        label.textContent = stop.name; // textContent keeps place names from being read as HTML
        L.marker([stop.latitude, stop.longitude], {
          icon: L.divIcon({ className: "pin", html: String(index + 1), iconSize: [28, 28] }),
          title: stop.name,
        })
          .bindPopup(label)
          .addTo(map);
      });
      if (stops.length > 0) {
        map.fitBounds(
          L.latLngBounds(stops.map((s) => [s.latitude, s.longitude])),
          { padding: [40, 40], maxZoom: 14 },
        );
      }
      remove = () => map.remove();
    });
    return () => {
      cancelled = true;
      remove?.();
    };
  }, [stops]);

  return <div ref={ref} className="isolate h-96 w-full border border-ink" aria-label="Map of stops" />;
}
