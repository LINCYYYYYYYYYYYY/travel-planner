"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import type { z } from "zod";
import { TripMap } from "@/components/trip-map";
import { api, sharedTripSchema } from "@/lib/api";
import { formatDate, tripDays } from "@/lib/trip";

type SharedTrip = z.infer<typeof sharedTripSchema>;

export default function SharedTripPage() {
  const { token } = useParams<{ token: string }>();
  const [trip, setTrip] = useState<SharedTrip | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api(sharedTripSchema, `/share/${encodeURIComponent(token)}`)
      .then(setTrip)
      .catch((e: Error) => setError(e.message));
  }, [token]);

  if (!trip) return <p className="text-muted">{error || "Loading"}</p>;

  return (
    <>
      <header className="border-b-2 border-ink pb-4">
        <h1 className="text-4xl">{trip.title}</h1>
        <p className="text-muted">
          {trip.destination} · {formatDate(trip.start_date)} to {formatDate(trip.end_date)} · read only
        </p>
      </header>
      {tripDays(trip.start_date, trip.end_date).map((date, i) => {
        const stops = trip.stops.filter((s) => s.day === i + 1);
        return (
          <section key={date} className="mt-8">
            <h2 className="text-2xl">Day {i + 1} · {formatDate(date)}</h2>
            {stops.length === 0 ? (
              <p className="text-muted">Nothing planned.</p>
            ) : (
              <div className="mt-3 grid gap-6 md:grid-cols-2">
                <ol className="list-decimal pl-5">
                  {stops.map((s) => <li key={s.id} className="py-1">{s.name}</li>)}
                </ol>
                <TripMap stops={stops} />
              </div>
            )}
          </section>
        );
      })}
    </>
  );
}
