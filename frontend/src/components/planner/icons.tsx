import type { ReactNode } from "react";

const base = { width: 28, height: 28, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round", "aria-hidden": true } as const;

const PATHS: Record<string, ReactNode> = {
  flight: <path d="M2 14l8-2-4-8 2-1 7 8 6-2c1-.3 2 .5 1 1.5l-5 3-1 6-2 .5-1-6-8-1z" />,
  train: <><rect x="5" y="3" width="14" height="14" rx="3" /><path d="M5 11h14M9 21l2-4M15 21l-2-4M9 7h.01M15 7h.01" /></>,
  bus: <><rect x="4" y="3" width="16" height="15" rx="3" /><path d="M4 11h16M7 21v-3M17 21v-3M8 15h.01M16 15h.01" /></>,
  cab: <><path d="M5 16l1.5-5.5A2 2 0 018.4 9h7.2a2 2 0 011.9 1.5L19 16" /><rect x="3" y="16" width="18" height="4" rx="1.5" /><path d="M7 20v1M17 20v1" /></>,
  bike: <><circle cx="6" cy="16" r="3.5" /><circle cx="18" cy="16" r="3.5" /><path d="M6 16l3-7h4l3 7M9 9H7M13 9l2-3h2" /></>,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5" /></>,
  cloud: <path d="M7 18a4 4 0 010-8 5 5 0 019.6 1.2A3.4 3.4 0 0117 18z" />,
  rain: <><path d="M7 15a4 4 0 010-8 5 5 0 019.6 1.2A3.4 3.4 0 0117 15z" /><path d="M8 18l-1 3M12 18l-1 3M16 18l-1 3" /></>,
  pin: <><path d="M12 21s7-6.2 7-11.5A7 7 0 005 9.5C5 14.8 12 21 12 21z" /><circle cx="12" cy="9.5" r="2.5" /></>,
};

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 28 }: { name: string; size?: number }) {
  return (
    <svg {...base} width={size} height={size}>
      {PATHS[name] ?? PATHS.pin}
    </svg>
  );
}
