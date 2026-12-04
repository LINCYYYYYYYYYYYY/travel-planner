"use client";

import { useState } from "react";
import type { Hero } from "@/lib/plan-api";
import type { Theme, ThemeId } from "@/lib/theme";

/** Foreground silhouette per theme. Drawn in the page colour so it blends into the content. */
function Silhouette({ id }: { id: ThemeId }) {
  const fill = "var(--color-cream)";
  switch (id) {
    case "beach":
    case "island":
      return (
        <svg viewBox="0 0 1200 160" preserveAspectRatio="none" className="h-full w-full" aria-hidden>
          <path className="wave-a" fill={fill} fillOpacity=".55" d="M0 90 Q150 50 300 90 T600 90 T900 90 T1200 90 V160 H0Z" />
          <path className="wave-b" fill={fill} d="M0 120 Q150 85 300 120 T600 120 T900 120 T1200 120 V160 H0Z" />
          <g fill="#2b1612" opacity=".85">
            <path d="M120 100 q4 -50 10 -80 l4 0 q-2 40 -6 80z" />
            <path d="M126 22 q-36 -6 -56 18 q30 -14 56 -8z M130 22 q30 -18 60 -2 q-34 -4 -58 12z M130 24 q26 6 40 32 q-24 -22 -42 -22z" />
          </g>
        </svg>
      );
    case "hills":
      return (
        <svg viewBox="0 0 1200 220" preserveAspectRatio="none" className="h-full w-full" aria-hidden>
          <path fill="#2f7d5b" fillOpacity=".5" d="M0 140 L140 60 L260 130 L400 40 L560 140 L700 70 L860 150 L1000 60 L1200 150 V220 H0Z" />
          <path fill="#1f5b41" fillOpacity=".7" d="M0 170 L120 110 L240 170 L380 100 L520 175 L680 120 L820 180 L980 115 L1200 180 V220 H0Z" />
          <path fill={fill} d="M0 200 Q300 170 600 200 T1200 195 V220 H0Z" />
        </svg>
      );
    case "desert":
    case "heritage":
      return (
        <svg viewBox="0 0 1200 200" preserveAspectRatio="none" className="h-full w-full" aria-hidden>
          <g fill="#7a2e12" fillOpacity=".75">
            <path d="M700 200 V110 h20 v-24 h14 v24 h30 v-40 q10 -22 20 0 v40 h30 v-30 h14 v30 h30 v-22 h16 v22 h26 V200Z" />
            <path d="M780 70 q10 -26 20 0z M860 110 q8 -20 16 0z" />
          </g>
          <path fill={fill} d="M0 170 Q200 130 400 165 T800 160 T1200 150 V200 H0Z" />
        </svg>
      );
    case "spiritual":
      return (
        <svg viewBox="0 0 1200 200" preserveAspectRatio="none" className="h-full w-full" aria-hidden>
          <g fill="#7c2d12" fillOpacity=".7">
            <path d="M200 200 V120 l30 -50 l30 50 V200Z M232 70 v-26 l3 0 v26z" />
            <path d="M300 200 V140 q40 -70 80 0 V200Z" />
          </g>
          <path fill={fill} d="M0 175 Q300 150 600 175 T1200 170 V200 H0Z" />
        </svg>
      );
    case "backwaters":
      return (
        <svg viewBox="0 0 1200 180" preserveAspectRatio="none" className="h-full w-full" aria-hidden>
          <g fill="#0b4d3a" opacity=".8">
            <path d="M80 150 q4 -60 8 -100 l4 0 q0 50 -4 100z M90 52 q-30 -10 -52 14 q26 -14 52 -8z M94 52 q28 -18 56 0 q-30 -6 -52 10z" />
            <path d="M500 140 h160 l-16 22 h-128z M560 140 v-30 h40 v30z" opacity=".8" />
          </g>
          <path className="wave-b" fill={fill} d="M0 150 Q150 130 300 150 T600 150 T900 150 T1200 150 V180 H0Z" />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 1200 180" preserveAspectRatio="none" className="h-full w-full" aria-hidden>
          <g fill="#3b1f5a" fillOpacity=".6">
            <path d="M60 180 V90 h40 V60 h30 v30 h30 V180Z M260 180 V70 h60 V180Z M420 180 V100 h50 v-30 h40 v60 h30 V180Z M700 180 V80 h24 V50 h20 V80 h40 V180Z M900 180 V110 h70 V180Z" />
          </g>
          <path fill={fill} d="M0 165 H1200 V180 H0Z" />
        </svg>
      );
  }
}

/** Fixed full-page backdrop: sky gradient, the destination photo once it loads, drifting clouds, a silhouette. */
export function Scene({ theme, hero }: { theme: Theme; hero: Hero | null }) {
  const [loadedUrl, setLoadedUrl] = useState<string | null>(null);
  const ready = hero?.url != null && loadedUrl === hero.url;
  return (
    <>
      <div
        className="fixed inset-0 -z-20 transition-[background] duration-1000"
        style={{ background: `linear-gradient(180deg, ${theme.sky[0]} 0%, ${theme.sky[1]} 100%)` }}
        aria-hidden
      />
      {hero?.url && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={hero.url}
          alt=""
          onLoad={() => setLoadedUrl(hero.url)}
          className={`kenburns fixed inset-0 -z-10 h-full w-full object-cover transition-opacity duration-1000 ${ready ? "opacity-100" : "opacity-0"}`}
        />
      )}
      <div className="fixed inset-0 -z-10 bg-gradient-to-b from-black/35 via-transparent to-[var(--color-cream)]" aria-hidden />
      <div className="pointer-events-none fixed inset-x-0 top-10 -z-10 h-40 overflow-hidden" aria-hidden>
        <span className="cloud" style={{ top: "10%", animationDuration: "70s" }} />
        <span className="cloud" style={{ top: "45%", animationDuration: "100s", animationDelay: "-30s", scale: "0.7" }} />
        <span className="cloud" style={{ top: "70%", animationDuration: "85s", animationDelay: "-55s", scale: "0.5" }} />
      </div>
      <div className="pointer-events-none fixed inset-x-0 bottom-0 -z-10 h-40 opacity-90" aria-hidden>
        <Silhouette id={theme.id} />
      </div>
      {hero?.url && ready && (
        <p className="fixed bottom-1 right-2 z-0 text-[10px] text-ink/70">
          Photo:{" "}
          <a className="underline" href={hero.credit_url} target="_blank" rel="noreferrer">{hero.credit_name}</a> /{" "}
          <a className="underline" href="https://unsplash.com/?utm_source=yatra&utm_medium=referral" target="_blank" rel="noreferrer">Unsplash</a>
        </p>
      )}
    </>
  );
}
