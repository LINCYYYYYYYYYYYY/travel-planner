"use client";

import { useEffect, useState } from "react";
import {
  fetchBrief,
  fetchHero,
  suggestPlaces,
  fetchPlaces,
  fetchStays,
  fetchTransport,
  type Brief,
  type Hero,
  type Location,
  type PlacesResult,
  type StaysResult,
  type Tier,
  type TransportResult,
} from "@/lib/plan-api";
import { inr } from "@/lib/money";
import { THEMES, themeFor } from "@/lib/theme";
import { Loader, type Task } from "./loader";
import { PlaceInput } from "./place-input";
import { Results } from "./results";
import { Scene } from "./scene";

type Step = "dest" | "origin" | "days" | "travelers" | "budget" | "tier";
const STEPS: Step[] = ["dest", "origin", "days", "travelers", "budget", "tier"];

export interface Trip {
  destination: Location;
  origin: Location;
  days: number;
  travelers: number;
  budget: number;
  tier: Tier;
}

export interface Loaded {
  transport: TransportResult;
  stays: StaysResult | null;
  places: PlacesResult | null;
  brief: Brief | null;
}

const TIERS: { id: Tier; name: string; hint: string }[] = [
  { id: "budget", name: "Budget", hint: "Dharamshalas, hostels, simple lodges" },
  { id: "comfort", name: "Comfort", hint: "3-star hotels, clean and central" },
  { id: "premium", name: "Premium", hint: "4 and 5 star, resorts" },
];

function Choice({ values, show, onPick }: { values: number[]; show: (n: number) => string; onPick: (n: number) => void }) {
  return (
    <div className="flex flex-wrap gap-3">
      {values.map((v) => (
        <button key={v} type="button" className="chip text-base" onClick={() => onPick(v)}>
          {show(v)}
        </button>
      ))}
    </div>
  );
}

function Custom({ label, max, onDone }: { label: string; max: number; onDone: (n: number) => void }) {
  const [text, setText] = useState("");
  const n = Number(text);
  const ok = Number.isInteger(n) && n >= 1 && n <= max;
  return (
    <form
      className="mt-6 flex items-end gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        if (ok) onDone(n);
      }}
    >
      <label className="flex-1">
        <span className="label">{label}</span>
        <input className="field" inputMode="numeric" value={text} onChange={(e) => setText(e.target.value.replace(/\D/g, ""))} />
      </label>
      <button className="btn btn-haldi" disabled={!ok}>Next</button>
    </form>
  );
}

/** The free map servers fail now and then: try once more before giving up. */
async function retried<T>(run: () => Promise<T>): Promise<T> {
  try {
    return await run();
  } catch {
    await new Promise((r) => setTimeout(r, 2000));
    return run();
  }
}

export function Planner() {
  const [step, setStep] = useState(0);
  const [a, setA] = useState<Partial<Trip>>({});
  const [phase, setPhase] = useState<"ask" | "loading" | "results">("ask");
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [hero, setHero] = useState<Hero | null>(null);
  const [quickBusy, setQuickBusy] = useState(false);

  const theme = a.destination ? themeFor(a.destination.name, a.destination.state) : THEMES.city;
  const destKey = a.destination ? `${a.destination.name}|${a.destination.state}` : "";
  useEffect(() => {
    if (!a.destination) return;
    let stale = false;
    // Most specific search first, then simpler ones, so small towns still get a photo.
    const name = a.destination.name;
    const queries = [`${name} ${theme.photoQuery}`, `${name} India`, name, `${theme.photoQuery} India`];
    void (async () => {
      for (const q of queries) {
        try {
          const h = await fetchHero(q);
          if (h.url) {
            if (!stale) setHero(h);
            return;
          }
        } catch {
          return;
        }
      }
    })();
    return () => {
      stale = true;
    };
    // The photo follows the destination only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [destKey]);

  async function quickPick(name: string) {
    setQuickBusy(true);
    try {
      const found = await suggestPlaces(name);
      if (found[0]) next({ destination: found[0] });
    } catch {
      setFailed("Search is busy. Type the place instead.");
    } finally {
      setQuickBusy(false);
    }
  }

  const name = STEPS[step];
  const next = (patch: Partial<Trip>) => {
    const merged = { ...a, ...patch };
    setA(merged);
    if (step < STEPS.length - 1) setStep(step + 1);
    else void search(merged as Trip);
  };

  async function search(trip: Trip) {
    setPhase("loading");
    setFailed(null);
    const dest = trip.destination.name;
    const labels = ["Measuring the route and fares", `Finding stays in ${dest}`, `Finding places to visit in ${dest}`, "Asking the travel guide for local tips"];
    setTasks(labels.map((label) => ({ label, done: false })));
    const mark = (i: number) => setTasks((t) => t.map((x, j) => (j === i ? { ...x, done: true } : x)));
    const track = <T,>(i: number, p: Promise<T>): Promise<T> => p.finally(() => mark(i));
    try {
      const base = {
        origin: trip.origin, destination: trip.destination, days: trip.days,
        travelers: trip.travelers, budget: trip.budget, tier: trip.tier,
      };
      const [transport, stays, places, brief] = await Promise.allSettled([
        track(0, fetchTransport(trip.origin, trip.destination, trip.travelers)),
        track(1, retried(() => fetchStays(trip.destination, Math.max(1, trip.days - 1), trip.travelers))),
        track(2, retried(() => fetchPlaces(trip.destination, []))),
        track(3, fetchBrief(base, [], [])),
      ]);
      if (transport.status === "rejected") throw transport.reason;
      setLoaded({
        transport: transport.value,
        stays: stays.status === "fulfilled" ? stays.value : null,
        places: places.status === "fulfilled" ? places.value : null,
        brief: brief.status === "fulfilled" && brief.value.source === "gemini" ? brief.value : null,
      });
      setPhase("results");
    } catch (e) {
      setFailed(e instanceof Error ? e.message : "Something went wrong.");
      setPhase("ask");
    }
  }

  const restart = () => {
    setPhase("ask");
    setStep(0);
    setA({});
    setLoaded(null);
  };

  if (phase === "loading") {
    return (
      <>
        <Scene theme={theme} hero={hero} />
        <Loader tasks={tasks} title={`Packing your bags for ${a.destination?.name ?? ""}...`} />
      </>
    );
  }
  if (phase === "results" && loaded) {
    return (
      <>
        <Scene theme={theme} hero={hero} />
        <Results trip={a as Trip} loaded={loaded} setLoaded={setLoaded} onRestart={restart} theme={theme} />
      </>
    );
  }

  return (
    <>
    <Scene theme={theme} hero={hero} />
    <section className="rise">
      <header className="mb-10 pt-6">
        <p className="hero-title text-sm font-black uppercase tracking-[0.3em]">Yatra</p>
        <h1 className="hero-title text-5xl font-black leading-none sm:text-6xl">
          {a.destination ? `Chalo, ${a.destination.name}!` : "Chalo, kahan ghoomna hai?"}
        </h1>
        <p className="hero-title mt-3 text-lg">{a.destination ? theme.tagline : "Trains, stays, places and the full rupee plan, in one go."}</p>
      </header>
      {failed && <p className="pop mb-6 bg-haldi px-4 py-3 text-sm font-bold">{failed}</p>}
      <div className="mb-3 flex items-center gap-1" aria-label={`Question ${step + 1} of ${STEPS.length}`}>
        {STEPS.map((s, i) => (
          <span key={s} className={`h-2 flex-1 border-2 border-ink ${i <= step ? "bg-kesari" : "bg-card"}`} />
        ))}
      </div>

      <div key={name} className="rise pop p-5 sm:p-7">
        {name === "dest" && (
          <>
            <h2 className="mb-4 text-2xl font-black">Where do you want to go?</h2>
            <PlaceInput placeholder="Goa, Manali, Jaipur, Munnar..." onPick={(destination) => next({ destination })} />
            <p className="mb-2 mt-6 text-xs font-black uppercase tracking-widest text-muted">Or start with</p>
            <div className="flex flex-wrap gap-2">
              {["Goa", "Manali", "Jaipur", "Ooty", "Kerala", "Varanasi", "Andaman", "Ladakh"].map((p, i) => (
                <button key={p} type="button" disabled={quickBusy} className="chip bob" style={{ animationDelay: `${i * 0.25}s` }} onClick={() => void quickPick(p)}>
                  {p}
                </button>
              ))}
            </div>
          </>
        )}
        {name === "origin" && (
          <>
            <h2 className="mb-4 text-2xl font-black">And where are you starting from?</h2>
            <PlaceInput placeholder="Your city" onPick={(origin) => next({ origin })} />
          </>
        )}
        {name === "days" && (
          <>
            <h2 className="mb-4 text-2xl font-black">How many days in {a.destination?.name}?</h2>
            <Choice values={[2, 3, 4, 5, 7, 10]} show={(n) => `${n} days`} onPick={(days) => next({ days })} />
            <Custom label="Or type a number (1 to 60)" max={60} onDone={(days) => next({ days })} />
          </>
        )}
        {name === "travelers" && (
          <>
            <h2 className="mb-4 text-2xl font-black">How many people are going?</h2>
            <Choice values={[1, 2, 3, 4, 6]} show={(n) => (n === 1 ? "Just me" : `${n} people`)} onPick={(travelers) => next({ travelers })} />
            <Custom label="Bigger group? Type a number (up to 20)" max={20} onDone={(travelers) => next({ travelers })} />
          </>
        )}
        {name === "budget" && (
          <>
            <h2 className="mb-1 text-2xl font-black">Total budget for the whole trip?</h2>
            <p className="mb-4 text-sm text-muted">For everyone together. A rough number is fine.</p>
            <Choice values={[10000, 25000, 50000, 100000, 200000]} show={inr} onPick={(budget) => next({ budget })} />
            <Custom label="Or type an amount in rupees" max={100_000_000} onDone={(budget) => next({ budget })} />
          </>
        )}
        {name === "tier" && (
          <>
            <h2 className="mb-4 text-2xl font-black">What kind of stay do you like?</h2>
            <div className="space-y-3">
              {TIERS.map((t) => (
                <button key={t.id} type="button" className="pop block w-full px-4 py-3 text-left hover:bg-haldi" onClick={() => next({ tier: t.id })}>
                  <span className="text-lg font-black">{t.name}</span>
                  <span className="ml-3 text-sm text-muted">{t.hint}</span>
                </button>
              ))}
            </div>
          </>
        )}
      </div>

      {step > 0 && (
        <button type="button" className="link mt-8" onClick={() => setStep(step - 1)}>
          Back
        </button>
      )}
    </section>
    </>
  );
}