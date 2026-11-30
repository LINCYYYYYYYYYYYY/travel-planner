"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { api, getToken, setToken, tokenSchema } from "@/lib/api";

export default function SignInPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (getToken()) router.replace("/trips");
  }, [router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true);
    setError("");
    try {
      const { access_token } = await api(tokenSchema, `/auth/${mode}`, "POST", body);
      setToken(access_token);
      router.push("/trips");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sign in failed");
      setBusy(false);
    }
  }

  return (
    <div className="grid gap-12 pt-10 md:grid-cols-2">
      <header>
        <h1 className="text-5xl leading-tight">Travel Planner</h1>
        <p className="mt-4 max-w-sm text-muted">
          Lay out each day, pin the places on a map, check the weather and keep the spending honest.
        </p>
      </header>
      <form onSubmit={submit} className="space-y-5 border-t-2 border-ink pt-6">
        <h2 className="text-2xl">{mode === "login" ? "Sign in" : "Create an account"}</h2>
        <label className="label">
          Email
          <input className="field text-ink" name="email" type="email" autoComplete="email" required />
        </label>
        <label className="label">
          Password (8 characters or more)
          <input
            className="field text-ink"
            name="password"
            type="password"
            minLength={8}
            maxLength={72}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            required
          />
        </label>
        {error && <p role="alert" className="text-sm text-accent">{error}</p>}
        <div className="flex items-center gap-4">
          <button className="btn btn-accent" disabled={busy}>
            {mode === "login" ? "Sign in" : "Sign up"}
          </button>
          <button
            type="button"
            className="link"
            onClick={() => setMode(mode === "login" ? "register" : "login")}
          >
            {mode === "login" ? "New here? Create an account" : "Have an account? Sign in"}
          </button>
        </div>
      </form>
    </div>
  );
}
