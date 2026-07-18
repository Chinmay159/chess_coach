"use client";

import { useCallback, useEffect, useState } from "react";

import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import ProfileDashboard from "@/components/ProfileDashboard";
import StoredGamesList from "@/components/StoredGamesList";
import { useAuth } from "@/components/AuthProvider";
import { generatePlayerProfile, getGamesMeta } from "@/lib/api";
import {
  clearCachedView,
  isSameMeta,
  readCachedView,
  writeCachedView,
  type ViewCacheMeta,
} from "@/lib/persistedView";
import type { PlayerProfile } from "@/types/profile";

type ViewState = "idle" | "loading" | "success" | "error";

function hasCurrentProfileShape(profile: PlayerProfile): boolean {
  return typeof profile.win_rate === "number";
}

export default function ProfilePage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [metaReady, setMetaReady] = useState(false);
  const [cacheMeta, setCacheMeta] = useState<ViewCacheMeta | null>(null);

  useEffect(() => {
    const userId = user?.id;
    if (!userId) {
      setMetaReady(true);
      setView("idle");
      setProfile(null);
      setCacheMeta(null);
      return;
    }

    const cacheKey = `chess-coach:profile:${userId}`;
    const cached = readCachedView<PlayerProfile>(cacheKey);
    if (cached && hasCurrentProfileShape(cached.data)) {
      setProfile(cached.data);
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

        if (cached && hasCurrentProfileShape(cached.data) && isSameMeta(cached.meta, nextMeta)) {
          setProfile(cached.data);
          setView("success");
        } else {
          clearCachedView(cacheKey);
          setProfile(null);
          setView("idle");
        }
      })
      .catch(() => {
        if (cached) {
          setProfile(cached.data);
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

  const handleGenerate = useCallback(async () => {
    const id = user?.id;
    if (!id) {
      setErrorMessage("Sign in to generate your profile.");
      setView("error");
      return;
    }
    setView("loading");
    setErrorMessage("");

    try {
      const data = await generatePlayerProfile();
      const meta = await getGamesMeta();
      const nextMeta: ViewCacheMeta = {
        total_games: meta.total_games,
        latest_game_id: meta.latest_game_id,
        latest_game_created_at: meta.latest_game_created_at,
      };
      setCacheMeta(nextMeta);
      setProfile(data);
      writeCachedView(`chess-coach:profile:${id}`, {
        meta: nextMeta,
        data,
      });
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
    <main className="page-shell">
      <header className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
          Profile
        </p>
        <h1 className="font-display mt-2 text-4xl font-bold text-[var(--primary)]">
          Your player profile
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--on-surface-variant)]">
          Aggregates every stored game into rates, patterns, strengths, and
          weaknesses, giving you a foundation for personalized coaching.
        </p>
      </header>

      {view !== "success" && (
        <div className="premium-panel rounded-2xl p-6">
          <div className="flex">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={view === "loading"}
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-6 py-3 text-sm font-bold text-[var(--on-primary)] shadow-md shadow-emerald-900/15 transition hover:bg-[var(--primary-container)] disabled:cursor-not-allowed disabled:opacity-40"
            >
              <span className="material-symbols-outlined text-xl">person_search</span>
              Generate My Profile
            </button>
          </div>
        </div>
      )}

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && profile && (
          <div className="space-y-8">
            <ProfileDashboard profile={profile} />
            <StoredGamesList allGamesHref="/games" allGamesLabel="See all games" />
          </div>
        )}
        {view === "idle" && metaReady && (
          <p className="premium-panel rounded-2xl px-6 py-8 text-sm text-[var(--on-surface-variant)]">
            {cacheMeta
              ? "Your profile will stay here until another game is added."
              : "Analyze games on the home page while signed in, then generate your profile here."}
          </p>
        )}
      </div>
    </main>
  );
}
