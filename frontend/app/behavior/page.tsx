"use client";

import { useCallback, useEffect, useState } from "react";

import BehaviorDashboard from "@/components/BehaviorDashboard";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import { useAuth } from "@/components/AuthProvider";
import { analyzeBehavior, getGamesMeta } from "@/lib/api";
import {
  clearCachedView,
  isSameMeta,
  readCachedView,
  writeCachedView,
  type ViewCacheMeta,
} from "@/lib/persistedView";
import type { BehaviorModel } from "@/types/behavior";

type ViewState = "idle" | "loading" | "success" | "error";

export default function BehaviorPage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [model, setModel] = useState<BehaviorModel | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [metaReady, setMetaReady] = useState(false);
  const [cacheMeta, setCacheMeta] = useState<ViewCacheMeta | null>(null);

  useEffect(() => {
    const userId = user?.id;
    if (!userId) {
      setMetaReady(true);
      setView("idle");
      setModel(null);
      setCacheMeta(null);
      return;
    }

    const cacheKey = `chess-coach:behavior:${userId}`;
    const cached = readCachedView<BehaviorModel>(cacheKey);
    if (cached) {
      setModel(cached.data);
      setView("success");
      setCacheMeta(cached.meta);
    }

    getGamesMeta()
      .then((meta) => {
        const nextMeta: ViewCacheMeta = {
          total_games: meta.total_games,
          latest_game_id: meta.latest_game_id,
          latest_game_created_at: meta.latest_game_created_at,
        };
        setCacheMeta(nextMeta);

        if (cached && isSameMeta(cached.meta, nextMeta)) {
          setModel(cached.data);
          setView("success");
        } else {
          clearCachedView(cacheKey);
          setModel(null);
          setView("idle");
        }
      })
      .catch(() => {
        if (cached) {
          setModel(cached.data);
          setView("success");
          setCacheMeta(cached.meta);
        } else {
          setView("idle");
        }
      })
      .finally(() => {
        setMetaReady(true);
      });
  }, [user?.id]);

  const handleAnalyze = useCallback(async () => {
    const id = user?.id;
    if (!id) {
      setErrorMessage("Sign in to analyze your play style.");
      setView("error");
      return;
    }
    setView("loading");
    setErrorMessage("");

    try {
      const data = await analyzeBehavior();
      const meta = await getGamesMeta();
      const nextMeta: ViewCacheMeta = {
        total_games: meta.total_games,
        latest_game_id: meta.latest_game_id,
        latest_game_created_at: meta.latest_game_created_at,
      };
      setCacheMeta(nextMeta);
      setModel(data);
      writeCachedView(`chess-coach:behavior:${id}`, {
        meta: nextMeta,
        data,
      });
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
    <main className="page-shell">
      <header className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
          Play Style
        </p>
        <h1 className="font-display mt-2 text-4xl font-bold text-[var(--primary)]">
          Play style & behavior
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--on-surface-variant)]">
          Rule-based patterns that explain why mistakes happen across tactics, strategy,
          and decision-making across your stored games.
        </p>
      </header>

      {view !== "success" && (
        <div className="premium-panel rounded-2xl p-6">
          <div className="flex">
            <button
              type="button"
              onClick={handleAnalyze}
              disabled={view === "loading"}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-6 py-3 text-sm font-bold text-[var(--on-primary)] shadow-md shadow-emerald-900/15 transition hover:bg-[var(--primary-container)] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <span className="material-symbols-outlined text-xl">psychology</span>
              Analyze My Play Style
            </button>
          </div>
        </div>
      )}

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && model && <BehaviorDashboard model={model} />}
        {view === "idle" && metaReady && (
          <p className="premium-panel rounded-2xl px-6 py-8 text-sm text-[var(--on-surface-variant)]">
            {cacheMeta
              ? "Your play style will stay here until another game is added."
              : "Save games while signed in on the home page, then analyze your behavioral patterns here."}
          </p>
        )}
      </div>
    </main>
  );
}
