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
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    const userId = user?.id;
    if (!userId) {
      setMetaReady(true);
      setView("idle");
      setModel(null);
      setCacheMeta(null);
      return;
    }

    let cancelled = false;
    const cacheKey = `chess-coach:v6:behavior:${userId}`;
    const cached = readCachedView<BehaviorModel>(cacheKey);
    if (cached) {
      setModel(cached.data);
      setView("success");
      setCacheMeta(cached.meta);
    }

    async function refreshBehavior(nextMeta: ViewCacheMeta) {
      setView("loading");
      setErrorMessage("");
      try {
        const data = await analyzeBehavior();
        if (cancelled) {
          return;
        }
        setCacheMeta(nextMeta);
        setModel(data);
        writeCachedView(cacheKey, {
          meta: nextMeta,
          data,
        });
        setView("success");
      } catch (error) {
        if (cancelled) {
          return;
        }
        setErrorMessage(
          error instanceof Error ? error.message : "Behavior analysis failed.",
        );
        setView("error");
      }
    }

    getGamesMeta()
      .then((meta) => {
        if (cancelled) {
          return;
        }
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
          void refreshBehavior(nextMeta);
        }
      })
      .catch(() => {
        if (cancelled) {
          return;
        }
        if (cached) {
          setModel(cached.data);
          setView("success");
          setCacheMeta(cached.meta);
        } else {
          setView("idle");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setMetaReady(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [retryKey, user?.id]);

  const handleRetry = useCallback(() => {
    setRetryKey((key) => key + 1);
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

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && model && <BehaviorDashboard model={model} />}
        {view === "idle" && metaReady && (
          <p className="premium-panel rounded-2xl px-6 py-8 text-sm text-[var(--on-surface-variant)]">
            {cacheMeta
              ? "Your play style is up to date."
              : "Save games while signed in on the home page to build your play style."}
          </p>
        )}
      </div>
    </main>
  );
}
