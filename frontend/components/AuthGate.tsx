"use client";

import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import LoadingState from "@/components/LoadingState";

type AuthMode = "signin" | "signup";

export default function AuthGate({ children }: { children: React.ReactNode }) {
  const { configured, loading, user, signIn, signUp } = useAuth();
  const [mode, setMode] = useState<AuthMode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [message, setMessage] = useState("");

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setMessage("");

    try {
      if (mode === "signin") {
        await signIn(email, password);
      } else {
        await signUp(email, password);
        setMessage("Account created. Check your email if confirmation is enabled.");
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (!configured) {
    return (
      <main className="mx-auto flex min-h-screen max-w-xl items-center px-4 py-12">
        <section className="w-full rounded-2xl border border-emerald-800/15 bg-white/85 p-6 text-stone-800 shadow-xl shadow-emerald-950/10">
          <h1 className="text-xl font-semibold text-stone-950">Supabase auth is not configured</h1>
          <p className="mt-3 text-sm text-stone-600">
            Add `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` to
            `frontend/.env.local`, then restart the frontend dev server.
          </p>
        </section>
      </main>
    );
  }

  if (loading) {
    return (
      <main className="mx-auto min-h-screen max-w-3xl px-4 py-12 sm:px-6">
        <LoadingState />
      </main>
    );
  }

  if (user) {
    return <>{children}</>;
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-xl items-center px-4 py-12">
      <section className="w-full rounded-2xl border border-emerald-800/15 bg-white/85 p-6 shadow-xl shadow-emerald-950/10 ring-1 ring-white/60">
        <p className="text-sm font-medium uppercase tracking-wider text-emerald-700">
          Chess Coach
        </p>
        <h1 className="mt-2 text-2xl font-bold text-stone-950">
          {mode === "signin" ? "Sign in to continue" : "Create your account"}
        </h1>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-stone-700">
              Email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              disabled={submitting}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-2 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 shadow-inner focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 disabled:opacity-50"
              required
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-stone-700">
              Password
            </label>
            <input
              id="password"
              type="password"
              value={password}
              disabled={submitting}
              onChange={(event) => setPassword(event.target.value)}
              className="mt-2 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 shadow-inner focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 disabled:opacity-50"
              minLength={6}
              required
            />
          </div>

          {message && <p className="text-sm text-amber-700">{message}</p>}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white shadow-md shadow-emerald-900/15 transition hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-40"
          >
            {submitting
              ? "Working..."
              : mode === "signin"
                ? "Sign in"
                : "Create account"}
          </button>
        </form>

        <button
          type="button"
          onClick={() => {
            setMode(mode === "signin" ? "signup" : "signin");
            setMessage("");
          }}
          className="mt-4 text-sm font-medium text-stone-600 transition hover:text-emerald-800"
        >
          {mode === "signin"
            ? "Need an account? Create one"
            : "Already have an account? Sign in"}
        </button>
      </section>
    </main>
  );
}
