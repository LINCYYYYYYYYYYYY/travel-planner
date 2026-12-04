"use client";

import { useEffect, useRef, useState } from "react";
import { inr } from "@/lib/money";

/** Counts up to a rupee value so a changing total feels alive. */
export function Rupees({ value }: { value: number }) {
  const [shown, setShown] = useState(value);
  const from = useRef(value);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setShown(value);
      return;
    }
    const start = performance.now();
    const origin = from.current;
    let raf = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 500);
      const eased = 1 - (1 - t) ** 3;
      const v = origin + (value - origin) * eased;
      setShown(v);
      from.current = v;
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  return <>{inr(Math.round(shown / 10) * 10)}</>;
}

const COLORS = ["#f7b500", "#c8281f", "#0a7a74", "#ff7a1a", "#138808", "#5a0f1f"];

/** One-shot burst of paper pieces. Remount with a new key to replay. */
export function Confetti() {
  return (
    <div className="pointer-events-none fixed inset-0 z-50 overflow-hidden" aria-hidden>
      {Array.from({ length: 48 }, (_, i) => (
        <span
          key={i}
          className="confetti"
          style={{
            left: `${(i * 37) % 100}%`,
            background: COLORS[i % COLORS.length],
            animationDelay: `${(i % 12) * 0.05}s`,
            animationDuration: `${1.6 + (i % 7) * 0.2}s`,
            rotate: `${(i * 53) % 360}deg`,
          }}
        />
      ))}
    </div>
  );
}
