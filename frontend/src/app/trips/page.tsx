"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { z } from "zod";
import { api, clearToken, getToken, tripSchema, tripSummarySchema, type TripSummary } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/trip";

export default function TripsPage() {
  const router = useRouter();
  const [trips, setTrips] = useState<TripSummary[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.replace("/");
      return;
    }
    api(z.array(tripSummarySchema), "/trips")
      .then(setTrips)
      .catch((e: Error) => setError(e.message));
  }, [router]);

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const trip = await api(tripSchema, "/trips", "POST", body);
      router.push(`/trips/${trip.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create the trip");
    }
  }

  return (
    <>
      <header className="flex items-baseline justify-between border-b-2 border-ink pb-4">
        <h1 className="text-4xl">Your trips</h1>
        <button
          className="link"
          onClick={() => {
            clearToken();
            router.push("/");
          }}
        >
          Sign out
        </button>
      </header>
      {error && <p role="alert" className="mt-4 text-sm text-accent">{error}</p>}
      <div className="mt-8 grid gap-12 md:grid-cols-[1.4fr_1fr]">
        <ul>
          {trips?.length === 0 && <li className="text-muted">No trips yet. Start one on this page.</li>}
          {trips?.map((trip) => (
            <li key={trip.id} className="border-b border-rule py-4">
              <Link href={`/trips/${trip.id}`} className="font-serif text-2xl hover:text-accent">
                {trip.title}
              </Link>
              <p className="text-sm text-muted">
                {trip.destination} · {formatDate(trip.start_date)} to {formatDate(trip.end_date)} ·{" "}
                {formatMoney(trip.budget)}
              </p>
            </li>
          ))}
        </ul>
        <form onSubmit={create} className="space-y-4">
          <h2 className="text-2xl">New trip</h2>
          <label className="label">Title<input className="field text-ink" name="title" maxLength={120} required /></label>
          <label className="label">Destination<input className="field text-ink" name="destination" maxLength={120} required /></label>
          <label className="label">Start<input className="field text-ink" name="start_date" type="date" required /></label>
          <label className="label">End<input className="field text-ink" name="end_date" type="date" required /></label>
          <label className="label">Budget (₹)<input className="field text-ink" name="budget" type="number" min="0" step="0.01" required /></label>
          <button className="btn btn-accent">Create trip</button>
        </form>
      </div>
    </>
  );
}
