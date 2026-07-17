"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import ProfileDashboard from "@/components/ProfileDashboard";
import { useAuth } from "@/components/AuthProvider";
import { generatePlayerProfile } from "@/lib/api";
import type { PlayerProfile } from "@/types/profile";

type ViewState = "idle" | "loading" | "success" | "error";

export default function ProfilePage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const handleGenerate = useCallback(async () => {
    const id = user?.id;
    if (!id) {
      setErrorMessage("Sign in to generate your profile.");
      setView("error");
      return;
    }
    setView("loading");
    setErrorMessage("");
    setProfile(null);

    try {
      const data = await generatePlayerProfile();
      setProfile(data);
      setView("success");
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Failed to generate profile.";
      setErrorMessage(message);
      setView("error");
    }
  }, [user?.id]);

  const handleRetry = useCallback(() => {
    setView("idle");
    setErrorMessage("");
  }, []);

  return (
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-12 sm:px-6">
      <nav className="mb-8 flex items-center justify-between text-sm">
        <Link href="/" className="text-slate-400 transition hover:text-emerald-400">
          ← Analyze games
        </Link>
        <Link
          href="/behavior"
          className="text-slate-400 transition hover:text-emerald-400"
        >
          Play style →
        </Link>
      </nav>

      <header className="mb-10 text-center">
        <p className="text-sm font-medium uppercase tracking-wider text-emerald-400">
          Chess Coach
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-white sm:text-4xl">
          Your player profile
        </h1>
        <p className="mx-auto mt-3 max-w-lg text-slate-400">
          Aggregates every stored game into rates, patterns, strengths, and
          weaknesses — a foundation for personalized coaching.
        </p>
      </header>

      <div className="space-y-6">
        <div className="flex justify-center">
          <button
            type="button"
            onClick={handleGenerate}
            disabled={view === "loading"}
            className="rounded-lg bg-emerald-500 px-6 py-3 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Generate My Profile
          </button>
        </div>
      </div>

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && profile && <ProfileDashboard profile={profile} />}
        {view === "idle" && (
          <p className="rounded-xl border border-slate-700/60 bg-slate-900/40 px-6 py-8 text-center text-sm text-slate-400">
            Analyze games on the home page while signed in, then generate your
            profile here.
          </p>
        )}
      </div>
    </main>
  );
}
