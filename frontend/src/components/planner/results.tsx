"use client";

import { useEffect, useMemo, useState, type Dispatch, type SetStateAction } from "react";
import {
  downloadPdf,
  fetchBrief,
  fetchFinal,
  fetchPlaces,
  fetchStays,
  type Finalized,
  type Interest,
  type PlanRequest,
  type Sight,
  type Stay,
  type Tier,
  type TransportOption,
} from "@/lib/plan-api";
import { hoursLabel, inr, inrRange } from "@/lib/money";
import type { Theme } from "@/lib/theme";
import { Confetti, Rupees } from "./fx";
import { Icon } from "./icons";
import type { Loaded, Trip } from "./planner";

type Tab = "guide" | "travel" | "stay" | "places" | "plan";
const TABS: { id: Tab; label: string }[] = [
  { id: "guide", label: "Guide" },
  { id: "travel", label: "Getting there" },
  { id: "stay", label: "Stay" },
  { id: "places", label: "Places" },
  { id: "plan", label: "My plan" },
];
const MODE_NAME = { flight: "FLIGHT", train: "TRAIN", bus: "BUS", cab: "CAB", bike: "BIKE" } as const;
const INTERESTS: { id: Interest; label: string }[] = [
  { id: "heritage", label: "Forts and history" },
  { id: "spiritual", label: "Temples and spiritual" },
  { id: "nature", label: "Nature and parks" },
  { id: "adventure", label: "Adventure" },
  { id: "family", label: "Family and kids" },
];
const TIER_LABEL: Record<Tier, string> = { budget: "Budget", comfort: "Comfort", premium: "Premium" };

interface Props {
  trip: Trip;
  loaded: Loaded;
  setLoaded: Dispatch<SetStateAction<Loaded | null>>;
  onRestart: () => void;
  theme: Theme;
}

export function Results({ trip, loaded, setLoaded, onRestart, theme }: Props) {
  const [party, setParty] = useState(0);
  const [tab, setTab] = useState<Tab>(loaded.brief ? "guide" : "travel");
  const [transport, setTransport] = useState<TransportOption | null>(null);
  const [stay, setStay] = useState<Stay | null>(null);
  const [picked, setPicked] = useState<Sight[]>([]);
  const [tierView, setTierView] = useState<Tier>(trip.tier);
  const [interests, setInterests] = useState<Interest[]>([]);
  const [busy, setBusy] = useState<"places" | "stays" | "pdf" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [final, setFinal] = useState<Finalized | null>(null);

  const plan: PlanRequest = useMemo(
    () => ({ ...trip, transport, stay, places: picked, brief: loaded.brief }),
    [trip, transport, stay, picked, loaded.brief],
  );

  useEffect(() => {
    let stale = false;
    const t = setTimeout(() => {
      fetchFinal(plan).then((f) => !stale && setFinal(f)).catch(() => !stale && setFinal(null));
    }, 250);
    return () => {
      stale = true;
      clearTimeout(t);
    };
  }, [plan]);

  const togglePlace = (p: Sight) =>
    setPicked((cur) => (cur.some((x) => x.id === p.id) ? cur.filter((x) => x.id !== p.id) : [...cur, p]));

  async function refinePlaces() {
    setBusy("places");
    setNotice(null);
    try {
      const places = await fetchPlaces(trip.destination, interests);
      setLoaded((l) => (l ? { ...l, places } : l));
      // Refresh the guide too, so its tips match what you said you enjoy. Best effort.
      const { origin, destination, days, travelers, budget, tier } = trip;
      fetchBrief({ origin, destination, days, travelers, budget, tier }, interests, places.places.map((p) => p.name))
        .then((brief) => brief.source === "gemini" && setLoaded((l) => (l ? { ...l, brief } : l)))
        .catch(() => undefined);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "Could not refresh places.");
    } finally {
      setBusy(null);
    }
  }

  async function retryStays() {
    setBusy("stays");
    setNotice(null);
    try {
      const stays = await fetchStays(trip.destination, Math.max(1, trip.days - 1), trip.travelers);
      setLoaded((l) => (l ? { ...l, stays } : l));
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "Could not load stays.");
    } finally {
      setBusy(null);
    }
  }

  async function pdf() {
    setBusy("pdf");
    setNotice(null);
    try {
      await downloadPdf(plan);
      setParty((n) => n + 1);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : "Could not build the PDF.");
    } finally {
      setBusy(null);
    }
  }

  const shownStays = (loaded.stays?.stays ?? []).filter((s) => s.tier === tierView).slice(0, 25);
  const verdictText = final && {
    within: "Fits your budget",
    tight: "May cross your budget at the top end",
    over: "Over your budget",
  }[final.verdict];

  return (
    <section className="rise">
      {party > 0 && <Confetti key={party} />}
      <header className="mb-6 pt-6">
        <p className="hero-title text-sm font-black uppercase tracking-widest">
          {trip.days} days · {trip.travelers} {trip.travelers === 1 ? "person" : "people"} · {inr(trip.budget)}
        </p>
        <h1 className="hero-title text-5xl font-black leading-tight sm:text-6xl">
          {trip.origin.name} <span className="text-haldi">→</span> {trip.destination.name}
        </h1>
        <p className="hero-title mt-1 text-lg">{theme.tagline}</p>
        <button type="button" className="mt-3 border-2 border-white/80 bg-black/30 px-3 py-1 text-xs font-bold text-white backdrop-blur hover:bg-black/50" onClick={onRestart}>
          Plan a different trip
        </button>
      </header>

      <nav className="pop mb-6 flex flex-wrap gap-2 p-3" aria-label="Plan sections">
        {TABS.map((t) => (
          <button key={t.id} type="button" className={`chip ${tab === t.id ? "chip-on" : ""}`} onClick={() => setTab(t.id)}>
            {t.label}
          </button>
        ))}
      </nav>
      {notice && <p className="pop mb-4 bg-haldi px-4 py-3 text-sm font-bold" role="alert">{notice}</p>}

      {tab === "guide" && (
        <div className="pop space-y-6 p-5 sm:p-7">
          {loaded.brief ? (
            <>
              <p className="text-lg leading-relaxed">{loaded.brief.overview}</p>
              <dl className="space-y-4 text-sm">
                <div><dt className="font-black uppercase tracking-wide text-accent">Best time</dt><dd>{loaded.brief.best_time}</dd></div>
                <div><dt className="font-black uppercase tracking-wide text-accent">Getting around</dt><dd>{loaded.brief.getting_around}</dd></div>
              </dl>
              <div>
                <h2 className="mb-2 text-xl font-black">Eat this</h2>
                <ul className="list-disc space-y-1 pl-5 text-sm">{loaded.brief.food.map((f) => <li key={f}>{f}</li>)}</ul>
              </div>
              <div>
                <h2 className="mb-2 text-xl font-black">Good to know</h2>
                <ul className="list-disc space-y-1 pl-5 text-sm">{loaded.brief.tips.map((t) => <li key={t}>{t}</li>)}</ul>
              </div>
              <p className="text-xs text-muted">Written by an AI travel guide. Check permits, timings and prices before you go.</p>
            </>
          ) : (
            <p className="text-sm text-muted">The travel guide is not available right now. Your travel, stay and places are below.</p>
          )}
        </div>
      )}

      {tab === "travel" && (
        <div className="space-y-4">
          <p className="text-sm text-muted">
            About {loaded.transport.distance_km} km{loaded.transport.road_distance ? " by road" : " (estimated)"}. Totals are
            round trip for all {trip.travelers}. Tap one to pick it.{loaded.transport.ai_priced && " Fares are AI estimates for this route."}
          </p>
          {loaded.transport.options.map((o, i) => {
            const on = transport?.id === o.id;
            return (
              <button key={o.id} type="button" aria-pressed={on} onClick={() => setTransport(on ? null : o)} style={{ animationDelay: `${i * 60}ms` }}
                className={`ticket lift rise block w-full pr-32 text-left ${on ? "bg-haldi" : ""}`}>
                {on && <span className="stamp">PICKED</span>}
                <span className="block p-4 pl-16">
                  <span className="absolute left-4 top-4 text-maroon"><Icon name={o.mode} size={32} /></span>
                  <span className="text-xs font-black tracking-widest text-accent">{MODE_NAME[o.mode]}</span>
                  <span className="block text-xl font-black">{o.label}</span>
                  <span className="block text-sm">{hoursLabel(o.hours)} each way · {inrRange(o.per_person_min, o.per_person_max)} per person one way</span>
                  <span className="mt-1 block text-xs text-muted">{o.note}</span>
                </span>
                <span className="absolute inset-y-0 right-0 grid w-[7.5rem] place-items-center p-2 text-center">
                  <span>
                    <span className="block text-xs text-muted">Round trip</span>
                    <span className="block text-sm font-black">{inr(o.total_min)}</span>
                    {o.total_max !== o.total_min && <span className="block text-xs">to {inr(o.total_max)}</span>}
                  </span>
                </span>
              </button>
            );
          })}
        </div>
      )}

      {tab === "stay" && (
        <div>
          <div className="mb-4 flex flex-wrap gap-2">
            {(Object.keys(TIER_LABEL) as Tier[]).map((t) => (
              <button key={t} type="button" className={`chip ${tierView === t ? "chip-on" : ""}`} onClick={() => setTierView(t)}>
                {TIER_LABEL[t]}
              </button>
            ))}
          </div>
          {loaded.stays === null && (
            <p className="pop p-4 text-sm">
              Stays did not load (the free map service was busy).{" "}
              <button type="button" className="link" disabled={busy === "stays"} onClick={retryStays}>Try again</button>
            </p>
          )}
          {loaded.stays && shownStays.length === 0 && (
            <p className="text-sm text-muted">No {TIER_LABEL[tierView].toLowerCase()} stays on the map here. Try another style.</p>
          )}
          <ul className="space-y-3">
            {shownStays.map((s) => {
              const on = stay?.id === s.id;
              return (
                <li key={s.id} className={`pop lift rise relative flex items-start justify-between gap-4 p-4 ${on ? "pop-sel" : ""}`}>
                  <div>
                    <p className="text-lg font-black">{s.name}</p>
                    <p className="text-sm capitalize text-muted">{s.kind}{s.stars ? ` · ${s.stars} star` : ""}</p>
                    <p className="mt-1 text-sm">{inrRange(s.per_night_min, s.per_night_max)} per {s.kind === "hostel" ? "bed" : "room"} per night</p>
                    <p className="text-xs text-muted">{s.rooms} {s.kind === "hostel" ? "bed(s)" : "room(s)"} · about {inrRange(s.total_min, s.total_max)} for the stay</p>
                    <a className="link" href={s.maps_url} target="_blank" rel="noreferrer">Open in Google Maps</a>
                  </div>
                  <button type="button" className={`btn shrink-0 ${on ? "btn-accent" : ""}`} aria-pressed={on} onClick={() => setStay(on ? null : s)}>
                    {on ? "Picked" : "Pick"}
                  </button>
                </li>
              );
            })}
          </ul>
          {loaded.stays && <p className="mt-4 text-xs text-muted">Stays come from Foursquare and OpenStreetMap. {loaded.stays.ai_priced ? "Prices are AI estimates for this city." : "Prices are typical for the type, not live rates."}</p>}
        </div>
      )}

      {tab === "places" && (
        <div>
          <div className="pop mb-6 p-4">
            <p className="font-black">Aur kya pasand hai? What do you enjoy?</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {INTERESTS.map((i) => {
                const on = interests.includes(i.id);
                return (
                  <button key={i.id} type="button" aria-pressed={on} className={`chip ${on ? "chip-on" : ""}`}
                    onClick={() => setInterests(on ? interests.filter((x) => x !== i.id) : [...interests, i.id])}>
                    {i.label}
                  </button>
                );
              })}
            </div>
            <button type="button" className="btn btn-haldi mt-4" disabled={busy === "places"} onClick={refinePlaces}>
              {busy === "places" ? "Searching..." : "Search again with these"}
            </button>
          </div>

          {loaded.places && loaded.places.weather.length > 0 && (
            <div className="mb-6 flex gap-2 overflow-x-auto pb-2" aria-label="Weather this week">
              {loaded.places.weather.map((w) => (
                <div key={w.date} className="pop min-w-20 shrink-0 p-2 text-center text-xs">
                  <p className="font-black">{new Date(w.date).toLocaleDateString("en-IN", { weekday: "short", day: "numeric" })}</p>
                  <div className="my-1 flex justify-center text-kesari"><Icon name={(w.rain_chance ?? 0) >= 50 ? "rain" : (w.rain_chance ?? 0) >= 20 ? "cloud" : "sun"} size={22} /></div>
                  <p>{Math.round(w.min_c)}° to {Math.round(w.max_c)}°</p>
                  <p className="text-peacock">{w.rain_chance ?? 0}% rain</p>
                </div>
              ))}
            </div>
          )}

          {loaded.places === null && <p className="pop p-4 text-sm">Places did not load. Use “Search again” above.</p>}
          {loaded.places && loaded.places.places.length === 0 && <p className="text-sm text-muted">Nothing found near {trip.destination.name}.</p>}
          <ul className="space-y-4">
            {loaded.places?.places.map((p) => {
              const on = picked.some((x) => x.id === p.id);
              return (
                <li key={p.id} className={`pop lift rise relative flex gap-4 p-3 ${on ? "pop-sel" : ""}`}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  {p.image ? <img src={p.image} alt="" className="h-24 w-24 shrink-0 border-2 border-ink object-cover" loading="lazy" />
                    : <div className="grid h-24 w-24 shrink-0 place-items-center border-2 border-ink bg-rule text-3xl font-black">{p.name[0]}</div>}
                  <div className="min-w-0 flex-1">
                    <p className="text-lg font-black leading-tight">{p.name}</p>
                    <p className="text-xs font-bold uppercase tracking-wide text-peacock">{p.category}</p>
                    <p className="mt-1 text-sm">{p.summary}</p>
                    {p.image_credit_name && p.image_credit_url && (
                      <p className="mt-1 text-[10px] text-muted">
                        Photo: <a className="underline" href={p.image_credit_url} target="_blank" rel="noreferrer">{p.image_credit_name}</a> / Unsplash
                      </p>
                    )}
                    <div className="mt-2 flex items-center gap-4">
                      <button type="button" className={`btn ${on ? "btn-accent" : ""}`} aria-pressed={on} onClick={() => togglePlace(p)}>
                        {on ? "Added" : "Add to plan"}
                      </button>
                      <a className="link" href={p.maps_url} target="_blank" rel="noreferrer">Map</a>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      {tab === "plan" && (
        <div>
          {final ? (
            <>
              <ul className="pop divide-y-2 divide-ink">
                {final.costs.map((c) => (
                  <li key={c.label} className="flex justify-between gap-4 p-3 text-sm">
                    <span>{c.label}</span>
                    <span className="font-bold">{inrRange(c.min, c.max)}</span>
                  </li>
                ))}
                <li className="flex justify-between bg-haldi p-3 font-black">
                  <span>Total</span>
                  <span>{inrRange(final.total_min, final.total_max)}</span>
                </li>
              </ul>
              <p className={`mt-3 font-black ${final.verdict === "within" ? "text-leaf" : "text-accent"}`}>{verdictText} ({inr(final.budget)})</p>
              <h2 className="mb-3 mt-8 text-2xl font-black">Day by day</h2>
              <ol className="space-y-3">
                {final.days.map((d) => (
                  <li key={d.day} className="pop p-3">
                    <p className="font-black">Day {d.day}</p>
                    <p className="text-sm">{d.places.map((p) => p.name).join(" · ") || "Free day. Add places from the Places tab."}</p>
                  </li>
                ))}
              </ol>
            </>
          ) : (
            <p className="text-sm text-muted">Pick a way to travel, a stay and a few places to see your plan.</p>
          )}
        </div>
      )}

      <div className="fixed inset-x-0 bottom-0 z-10 border-t-2 border-ink bg-card">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-5 py-3">
          <div className="text-sm">
            <p className="text-xs text-muted">Estimated total</p>
            <p className="font-black">{final ? <><Rupees value={final.total_min} /> to <Rupees value={final.total_max} /></> : "..."}</p>
          </div>
          <button type="button" className="btn btn-accent" disabled={busy === "pdf" || !transport} onClick={pdf}
            title={transport ? undefined : "Pick how you will travel first"}>
            {busy === "pdf" ? "Building PDF..." : "Download PDF plan"}
          </button>
        </div>
      </div>
    </section>
  );
}
