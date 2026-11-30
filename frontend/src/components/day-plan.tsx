"use client";

import { useState, type FormEvent } from "react";
import { api, placesSchema, tripSchema, type Place, type Trip } from "@/lib/api";
import { moveItem } from "@/lib/trip";

type Run = (action: () => Promise<Trip>) => Promise<void>;

export function DayPlan({ trip, day, run }: { trip: Trip; day: number; run: Run }) {
  const [places, setPlaces] = useState<Place[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState("");
  const stops = trip.stops.filter((s) => s.day === day);
  const base = `/trips/${trip.id}/stops`;

  // Search runs on submit only: Nominatim forbids search-as-you-type.
  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const q = String(new FormData(event.currentTarget).get("q"));
    setSearching(true);
    setError("");
    try {
      setPlaces(await api(placesSchema, `/places?q=${encodeURIComponent(q)}`));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Search failed");
    } finally {
      setSearching(false);
    }
  }

  const reorder = (index: number, step: -1 | 1) =>
    run(() =>
      api(tripSchema, `${base}/order`, "PUT", {
        day,
        stop_ids: moveItem(stops, index, step).map((s) => s.id),
      }),
    );

  return (
    <div>
      <ol>
        {stops.length === 0 && <li className="py-3 text-muted">Nothing planned for this day yet.</li>}
        {stops.map((stop, index) => (
          <li key={stop.id} className="flex gap-3 border-b border-rule py-3">
            <span className="font-serif text-2xl text-accent">{index + 1}</span>
            <div className="min-w-0 flex-1">
              <p>{stop.name}</p>
              {stop.note && <p className="text-sm text-muted">{stop.note}</p>}
              <div className="mt-1 flex gap-4">
                <button className="link" disabled={index === 0} onClick={() => reorder(index, -1)}>Move up</button>
                <button className="link" disabled={index === stops.length - 1} onClick={() => reorder(index, 1)}>Move down</button>
                <button className="link" onClick={() => run(() => api(tripSchema, `${base}/${stop.id}`, "DELETE"))}>Remove</button>
              </div>
            </div>
          </li>
        ))}
      </ol>
      <form onSubmit={search} className="mt-4 flex items-end gap-3">
        <label className="label flex-1">
          Add a place
          <input className="field text-ink" name="q" minLength={2} maxLength={120} placeholder="Fort Kochi" required />
        </label>
        <button className="btn" disabled={searching}>{searching ? "Searching" : "Search"}</button>
      </form>
      {error && <p role="alert" className="mt-2 text-sm text-accent">{error}</p>}
      {places?.length === 0 && <p className="mt-2 text-sm text-muted">No places found.</p>}
      <ul>
        {places?.map((place) => (
          <li key={`${place.latitude},${place.longitude},${place.name}`}>
            <button
              className="w-full border-b border-rule py-2 text-left text-sm hover:text-accent"
              onClick={() => {
                setPlaces(null);
                void run(() => api(tripSchema, base, "POST", { day, ...place }));
              }}
            >
              + {place.name}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
