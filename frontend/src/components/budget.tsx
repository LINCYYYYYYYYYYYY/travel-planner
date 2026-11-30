"use client";

import type { FormEvent } from "react";
import { api, tripSchema, type Trip } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/trip";

type Run = (action: () => Promise<Trip>) => Promise<void>;

export function Budget({ trip, run }: { trip: Trip; run: Run }) {
  const spent = trip.expenses.reduce((sum, e) => sum + Math.round(e.amount * 100), 0) / 100;
  const left = trip.budget - spent;
  const base = `/trips/${trip.id}/expenses`;

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    await run(async () => {
      const next = await api(tripSchema, base, "POST", body);
      form.reset();
      return next;
    });
  }

  return (
    <section>
      <h2 className="text-2xl">Budget</h2>
      <p className="mt-1 text-sm text-muted">
        {formatMoney(spent)} spent of {formatMoney(trip.budget)}
      </p>
      <p className={`font-serif text-3xl ${left < 0 ? "text-accent" : ""}`}>
        {formatMoney(Math.abs(left))} {left < 0 ? "over" : "left"}
      </p>
      <ul>
        {trip.expenses.map((e) => (
          <li key={e.id} className="flex justify-between gap-3 border-b border-rule py-2 text-sm">
            <span>{e.category} · {formatDate(e.spent_on)}</span>
            <span className="flex gap-3">
              {formatMoney(e.amount)}
              <button className="link" onClick={() => run(() => api(tripSchema, `${base}/${e.id}`, "DELETE"))}>Remove</button>
            </span>
          </li>
        ))}
      </ul>
      <form onSubmit={add} className="mt-4 grid grid-cols-2 gap-3">
        <label className="label">Amount (₹)<input className="field text-ink" name="amount" type="number" min="0.01" step="0.01" required /></label>
        <label className="label">Category<input className="field text-ink" name="category" maxLength={40} required /></label>
        <label className="label">Date<input className="field text-ink" name="spent_on" type="date" defaultValue={trip.start_date} required /></label>
        <button className="btn self-end">Add expense</button>
      </form>
    </section>
  );
}
