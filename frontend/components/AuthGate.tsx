"use client";

import { useEffect, useRef, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import LandingPage from "@/components/LandingPage";
import SecondMoveLogo from "@/components/SecondMoveLogo";

type AuthMode = "signin" | "signup";

export default function AuthGate({ children }: { children: React.ReactNode }) {
  const { configured, loading, user, signIn, signInWithGoogle, signUp } = useAuth();
  const [mode, setMode] = useState<AuthMode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [googleSubmitting, setGoogleSubmitting] = useState(false);
  const [message, setMessage] = useState("");
  const [showAuth, setShowAuth] = useState(false);
  const wasSignedIn = useRef(false);

  useEffect(() => {
    const storedTheme = window.localStorage.getItem("secondmove:theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const shouldUseDark = storedTheme ? storedTheme === "dark" : prefersDark;

    document.documentElement.classList.toggle("dark", shouldUseDark);
  }, []);

  useEffect(() => {
    if (user) {
      wasSignedIn.current = true;
    } else if (wasSignedIn.current) {
      setShowAuth(false);
      setMode("signin");
      setMessage("");
      wasSignedIn.current = false;
    }
  }, [user]);

  function openAuth(nextMode: AuthMode) {
    setMode(nextMode);
    setMessage("");
    setShowAuth(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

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

  async function handleGoogleSignIn() {
    setGoogleSubmitting(true);
    setMessage("");

    try {
      await signInWithGoogle();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Google sign-in failed.");
      setGoogleSubmitting(false);
    }
  }

  if (!configured) {
    return (
      <main className="mx-auto flex min-h-screen max-w-xl items-center bg-[var(--surface)] px-4 py-12 text-[var(--on-surface)]">
        <section className="premium-panel w-full rounded-2xl p-6">
          <h1 className="text-xl font-semibold text-[var(--on-surface)]">Supabase auth is not configured</h1>
          <p className="mt-3 text-sm text-[var(--on-surface-variant)]">
            Add `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` to
            `frontend/.env.local`, then restart the frontend dev server.
          </p>
        </section>
      </main>
    );
  }

  if (loading) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl items-center bg-[var(--surface)] px-4 py-12 text-[var(--on-surface)] sm:px-6">
        <section className="premium-panel w-full rounded-2xl p-8 text-center">
          <p className="text-sm font-semibold uppercase tracking-wider text-[var(--primary)]">
            SecondMove
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-[var(--on-surface)] sm:text-4xl">
            Learn from your games
          </h1>
          <p className="mx-auto mt-3 max-w-lg text-sm text-[var(--on-surface-variant)]">
            Getting your account ready...
          </p>
        </section>
      </main>
    );
  }

  if (user) {
    return <>{children}</>;
  }

  if (!showAuth) {
    return <LandingPage onAuthenticate={openAuth} />;
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--surface)] px-4 py-12 text-[var(--on-surface)]">
      <section className="premium-panel w-full max-w-xl rounded-2xl p-6 sm:p-8">
        <div className="flex items-center justify-between gap-4">
          <button type="button" onClick={() => setShowAuth(false)} aria-label="Back to homepage">
            <SecondMoveLogo compact />
          </button>
          <button
            type="button"
            onClick={() => setShowAuth(false)}
            className="flex h-10 w-10 items-center justify-center rounded-full text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)]"
            aria-label="Back to homepage"
            title="Back to homepage"
          >
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>
        <h1 className="mt-2 text-2xl font-bold text-[var(--on-surface)]">
          {mode === "signin" ? "Sign in to continue" : "Create your account"}
        </h1>

        <button
          type="button"
          onClick={handleGoogleSignIn}
          disabled={submitting || googleSubmitting}
          className="mt-6 flex w-full items-center justify-center gap-3 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-3 text-sm font-semibold text-[var(--on-surface)] shadow-sm transition hover:border-[var(--primary)] hover:bg-[var(--surface-container)] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <svg aria-hidden="true" viewBox="0 0 48 48" className="h-5 w-5 shrink-0">
            <path
              fill="#FFC107"
              d="M43.6 20.5H42V20H24v8h11.3C33.7 32 29.3 35 24 35c-6.1 0-11-4.9-11-11s4.9-11 11-11c2.8 0 5.3 1 7.3 2.8l5.7-5.7C33.5 7.2 29 5.5 24 5.5 13.5 5.5 5 14 5 24.5S13.5 43.5 24 43.5 43 35 43 24.5c0-1.3-.1-2.4-.4-4Z"
            />
            <path
              fill="#FF3D00"
              d="M6.3 14.7 12.9 19.5C14.7 15.4 19 12.5 24 12.5c2.8 0 5.3 1 7.3 2.8l5.7-5.7C33.5 7.2 29 5.5 24 5.5c-7.3 0-13.6 4.1-16.8 10.2Z"
            />
            <path
              fill="#4CAF50"
              d="M24 43.5c4.9 0 9.4-1.8 12.8-4.8l-5.9-5C29 35.4 26.7 36.3 24 36.3c-5.2 0-9.5-3-11.3-7.5l-6.5 5C9.3 39.8 16.1 43.5 24 43.5Z"
            />
            <path
              fill="#1976D2"
              d="M43 24.5c0-1.3-.1-2.4-.4-4H24v8h11.3c-.9 2.4-2.6 4.3-4.8 5.5l5.9 5C39.6 35.9 43 30.9 43 24.5Z"
            />
          </svg>
          {googleSubmitting ? "Connecting..." : "Continue with Google"}
        </button>

        <div className="my-6 flex items-center gap-3 text-xs uppercase tracking-[0.25em] text-[var(--on-surface-variant)]">
          <span className="h-px flex-1 bg-[var(--outline-variant)]" />
          or
          <span className="h-px flex-1 bg-[var(--outline-variant)]" />
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium text-[var(--on-surface)]">
              Email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              disabled={submitting}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-2 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-2 text-sm text-[var(--on-surface)] shadow-inner outline-none transition placeholder:text-[var(--on-surface-variant)] focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--secondary-container)] disabled:opacity-50"
              required
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-[var(--on-surface)]">
              Password
            </label>
            <input
              id="password"
              type="password"
              value={password}
              disabled={submitting}
              onChange={(event) => setPassword(event.target.value)}
              className="mt-2 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-2 text-sm text-[var(--on-surface)] shadow-inner outline-none transition placeholder:text-[var(--on-surface-variant)] focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--secondary-container)] disabled:opacity-50"
              minLength={6}
              required
            />
          </div>

          {message && (
            <p className="rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container)] px-3 py-2 text-sm text-[var(--on-surface)]">
              {message}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-[var(--primary)] px-5 py-2.5 text-sm font-semibold text-[var(--on-primary)] shadow-md shadow-emerald-900/15 transition hover:bg-[var(--primary-container)] disabled:cursor-not-allowed disabled:opacity-40"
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
          className="mt-4 text-sm font-medium text-[var(--on-surface-variant)] transition hover:text-[var(--primary)]"
        >
          {mode === "signin"
            ? "Need an account? Create one"
            : "Already have an account? Sign in"}
        </button>
      </section>
    </main>
  );
}
