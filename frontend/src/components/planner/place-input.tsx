"use client";

import { useEffect, useState } from "react";
import { suggestPlaces, type Location } from "@/lib/plan-api";

interface Props {
  placeholder: string;
  onPick: (place: Location) => void;
}

export function PlaceInput({ placeholder, onPick }: Props) {
  const [text, setText] = useState("");
  const [options, setOptions] = useState<Location[]>([]);
  const [state, setState] = useState<"idle" | "loading" | "empty" | "error">("idle");

  useEffect(() => {
    const q = text.trim();
    if (q.length < 2) return;
    let stale = false;
    const timer = setTimeout(() => {
      setState("loading");
      suggestPlaces(q)
        .then((found) => {
          if (stale) return;
          setOptions(found);
          setState(found.length ? "idle" : "empty");
        })
        .catch(() => !stale && setState("error"));
    }, 300);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
  }, [text]);

  const shown = text.trim().length >= 2 ? options : [];
  return (
    <div>
      <input
        className="field"
        autoFocus
        value={text}
        placeholder={placeholder}
        onChange={(e) => setText(e.target.value)}
        aria-label={placeholder}
      />
      <ul className="mt-3 space-y-2">
        {shown.map((o) => (
          <li key={`${o.latitude},${o.longitude}`}>
            <button type="button" className="pop w-full px-4 py-3 text-left font-bold hover:bg-haldi" onClick={() => onPick(o)}>
              {o.name}
              {o.state && <span className="ml-2 text-sm font-normal text-muted">{o.state}</span>}
            </button>
          </li>
        ))}
      </ul>
      {state === "loading" && <p className="mt-3 text-sm text-muted">Searching India...</p>}
      {state === "empty" && <p className="mt-3 text-sm text-muted">No Indian place found. Try another spelling.</p>}
      {state === "error" && <p className="mt-3 text-sm text-accent">Search is busy. Type again in a moment.</p>}
    </div>
  );
}
