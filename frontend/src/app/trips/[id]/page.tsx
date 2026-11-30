"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { Budget } from "@/components/budget";
import { DayPlan } from "@/components/day-plan";
import { TripMap } from "@/components/trip-map";
import {
  api, apiVoid, forecastSchema, getToken, shareSchema, tripSchema,
  type Forecast, type Trip,
} from "@/lib/api";
import { formatDate, tripDays } from "@/lib/trip";

export default function TripPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [trip, setTrip] = useState<Trip | null>(null);
  const [day, setDay] = useState(1);
  const [forecast, setForecast] = useState<Forecast | null>(null);
  const [weatherError, setWeatherError] = useState("");
  const [error, setError] = useState("");
  const firstStop = trip?.stops[0]?.id;

  useEffect(() => {
    if (!getToken()) {
      router.replace("/");
      return;
    }
    api(tripSchema, `/trips/${encodeURIComponent(id)}`)
      .then(setTrip)
      .catch((e: Error) => setError(e.message));
  }, [id, router]);

  // The forecast follows the first stop, so refetch when it changes.
  useEffect(() => {
    if (trip?.id === undefined) return;
    setWeatherError("");
    api(forecastSchema, `/trips/${trip.id}/weather`)
      .then(setForecast)
      .catch((e: Error) => setWeatherError(e.message));
  }, [trip?.id, firstStop]);

  // Memoised so the map is rebuilt only when the stops or the day change.
  const dayStops = useMemo(() => trip?.stops.filter((s) => s.day === day) ?? [], [trip?.stops, day]);

  async function run(action: () => Promise<Trip>) {
    setError("");
    try {
      setTrip(await action());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    }
  }

  if (!trip) {
    return (
      <>
        <Link href="/trips" className="link">All trips</Link>
        <p className="mt-4 text-muted">{error || "Loading"}</p>
      </>
    );
  }

  const days = tripDays(trip.start_date, trip.end_date);
  const shareUrl = trip.share_token ? `${window.location.origin}/share/${trip.share_token}` : "";

  const share = () =>
    run(async () => {
      const { share_token } = await api(shareSchema, `/trips/${trip.id}/share`, "POST");
      return { ...trip, share_token };
    });
  const unshare = () =>
    run(async () => {
      await apiVoid(`/trips/${trip.id}/share`, "DELETE");
      return { ...trip, share_token: null };
    });

  async function remove() {
    if (!trip || !window.confirm(`Delete "${trip.title}"? This cannot be undone.`)) return;
    try {
      await apiVoid(`/trips/${trip.id}`, "DELETE");
      router.push("/trips");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not delete the trip");
    }
  }

  return (
    <>
      <Link href="/trips" className="link">All trips</Link>
      <header className="mt-3 border-b-2 border-ink pb-4">
        <h1 className="text-4xl">{trip.title}</h1>
        <p className="text-muted">
          {trip.destination} · {formatDate(trip.start_date)} to {formatDate(trip.end_date)}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-4">
          {shareUrl ? (
            <>
              <a href={shareUrl} className="link break-all">{shareUrl}</a>
              <button className="link" onClick={unshare}>Stop sharing</button>
            </>
          ) : (
            <button className="btn" onClick={share}>Create share link</button>
          )}
          <button className="link" onClick={remove}>Delete trip</button>
        </div>
      </header>
      {error && <p role="alert" className="mt-4 text-sm text-accent">{error}</p>}

      <nav className="mt-6 flex gap-2 overflow-x-auto pb-2" aria-label="Days">
        {days.map((date, i) => (
          <button
            key={date}
            className={`btn shrink-0 ${day === i + 1 ? "btn-accent" : ""}`}
            aria-pressed={day === i + 1}
            onClick={() => setDay(i + 1)}
          >
            Day {i + 1} · {formatDate(date)}
          </button>
        ))}
      </nav>

      <div className="mt-6 grid gap-10 md:grid-cols-2">
        {/* keyed by day so search results do not carry across days */}
        <DayPlan key={day} trip={trip} day={day} run={run} />
        <TripMap stops={dayStops} />
        <section>
          <h2 className="text-2xl">Weather</h2>
          {weatherError && <p className="text-sm text-accent">{weatherError}</p>}
          {forecast?.length === 0 && (
            <p className="text-sm text-muted">No forecast yet. It covers the next 16 days.</p>
          )}
          <ul>
            {forecast?.map((f) => (
              <li key={f.date} className="flex justify-between border-b border-rule py-2 text-sm">
                <span>{formatDate(f.date)}</span>
                <span>
                  {Math.round(f.min_c)}° to {Math.round(f.max_c)}°C
                  {f.rain_chance !== null && ` · ${f.rain_chance}% rain`}
                </span>
              </li>
            ))}
          </ul>
          <a href="https://open-meteo.com/" className="link">Weather data by Open-Meteo.com</a>
        </section>
        <Budget trip={trip} run={run} />
      </div>
    </>
  );
}
