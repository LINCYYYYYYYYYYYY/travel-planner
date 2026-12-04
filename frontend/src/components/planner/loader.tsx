"use client";

import { useEffect, useState } from "react";

export interface Task {
  label: string;
  done: boolean;
}

/** Train rides along a track. Progress is real: one step per finished request, eased in between. */
export function Loader({ tasks, title }: { tasks: Task[]; title: string }) {
  const done = tasks.filter((t) => t.done).length;
  const target = (done / tasks.length) * 100;
  const [shown, setShown] = useState(4);
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const id = setTimeout(() => setSlow(true), 12000);
    return () => clearTimeout(id);
  }, []);

  useEffect(() => {
    const id = setInterval(() => {
      setShown((s) => {
        if (s < target) return Math.min(target, s + 8);
        const ceiling = Math.min(95, target + 100 / tasks.length - 6);
        return s + (ceiling - s) * 0.04;
      });
    }, 150);
    return () => clearInterval(id);
  }, [target, tasks.length]);

  const pct = done === tasks.length ? 100 : Math.round(shown);
  return (
    <section aria-live="polite" className="rise pop mt-8 p-6 sm:p-8">
      <h2 className="text-3xl font-black">{title}</h2>
      <div className="relative mt-10 h-14">
        <div className="absolute inset-x-0 bottom-3 h-1.5 bg-ink" />
        <div
          className="absolute bottom-3 h-1.5 bg-haldi transition-[width] duration-200"
          style={{ width: `${pct}%` }}
        />
        <div className="chug absolute bottom-3 transition-[left] duration-200" style={{ left: `calc(${pct}% - 56px)` }}>
          <svg width="56" height="34" viewBox="0 0 56 34" aria-hidden>
            <rect x="2" y="8" width="34" height="18" fill="#c8281f" stroke="#2b1612" strokeWidth="2" />
            <rect x="36" y="2" width="14" height="24" fill="#0a7a74" stroke="#2b1612" strokeWidth="2" />
            <rect x="40" y="6" width="6" height="7" fill="#fff4dc" />
            <rect x="8" y="12" width="6" height="6" fill="#f7b500" />
            <rect x="18" y="12" width="6" height="6" fill="#f7b500" />
            <circle cx="12" cy="29" r="4" fill="#2b1612" />
            <circle cx="28" cy="29" r="4" fill="#2b1612" />
            <circle cx="44" cy="29" r="4" fill="#2b1612" />
          </svg>
        </div>
      </div>
      <p className="mt-2 text-sm font-bold">{pct}%</p>
      {slow && pct < 100 && (
        <p className="pop mt-6 bg-haldi px-4 py-3 text-sm font-bold">
          The free map servers are slow today. Still working, hang on a little.
        </p>
      )}
      <ul className="mt-6 space-y-2">
        {tasks.map((t) => (
          <li key={t.label} className="flex items-center gap-3 text-sm">
            <span className={`grid h-5 w-5 place-items-center border-2 border-ink text-xs ${t.done ? "bg-leaf text-cream" : "bg-card"}`}>
              {t.done ? "✓" : ""}
            </span>
            <span className={t.done ? "text-muted line-through" : "font-bold"}>{t.label}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
