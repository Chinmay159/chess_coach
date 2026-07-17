"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import BehaviorDashboard from "@/components/BehaviorDashboard";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import { useAuth } from "@/components/AuthProvider";
import { analyzeBehavior } from "@/lib/api";
import type { BehaviorModel } from "@/types/behavior";

type ViewState = "idle" | "loading" | "success" | "error";

export default function BehaviorPage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [model, setModel] = useState<BehaviorModel | null>(null);
  const [errorMessage, setErrorMessage] = useState("");

  const handleAnalyze = useCallback(async () => {
    const id = user?.id;
    if (!id) {
      setErrorMessage("Sign in to analyze your play style.");
      setView("error");
      return;
    }
    setView("loading");
    setErrorMessage("");
    setModel(null);

    try {
      const data = await analyzeBehavior();
      setModel(data);
      setView("success");
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Behavior analysis failed.";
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
          href="/profile"
          className="text-slate-400 transition hover:text-emerald-400"
        >
          Player profile →
        </Link>
      </nav>

      <header className="mb-10 text-center">
        <p className="text-sm font-medium uppercase tracking-wider text-emerald-400">
          Chess Coach
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-white sm:text-4xl">
          Play style & behavior
        </h1>
        <p className="mx-auto mt-3 max-w-lg text-slate-400">
          Rule-based patterns that explain why mistakes happen — tactics, strategy,
          and decision-making across your stored games.
        </p>
      </header>

      <div className="space-y-6">
        <div className="flex justify-center">
          <button
            type="button"
            onClick={handleAnalyze}
            disabled={view === "loading"}
            className="rounded-lg bg-emerald-500 px-6 py-3 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Analyze My Play Style
          </button>
        </div>
      </div>

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && model && <BehaviorDashboard model={model} />}
        {view === "idle" && (
          <p className="rounded-xl border border-slate-700/60 bg-slate-900/40 px-6 py-8 text-center text-sm text-slate-400">
            Save games while signed in on the home page, then analyze your behavioral
            patterns here.
          </p>
        )}
      </div>
    </main>
  );
}
