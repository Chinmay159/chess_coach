"use client";

import Link from "next/link";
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
    if (cached) {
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

        if (cached && isSameMeta(cached.meta, nextMeta)) {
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
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-10 sm:px-6">
      <nav className="mb-8 flex items-center justify-between text-sm">
        <Link href="/" className="font-medium text-stone-600 transition hover:text-emerald-800">
          ← Analyze games
        </Link>
        <Link
          href="/behavior"
          className="font-medium text-stone-600 transition hover:text-emerald-800"
        >
          Play style →
        </Link>
      </nav>

      <header className="mb-10 text-center">
        <p className="text-sm font-semibold uppercase tracking-wider text-emerald-700">
          Chess Coach
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-stone-950 sm:text-4xl">
          Your player profile
        </h1>
        <p className="mx-auto mt-3 max-w-lg text-stone-600">
          Aggregates every stored game into rates, patterns, strengths, and
          weaknesses — a foundation for personalized coaching.
        </p>
      </header>

      {view !== "success" && (
        <div className="space-y-6">
          <div className="flex justify-center">
            <button
              type="button"
              onClick={handleGenerate}
              disabled={view === "loading"}
              className="rounded-lg bg-emerald-700 px-6 py-3 text-sm font-semibold text-white shadow-md shadow-emerald-900/15 transition hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-40"
            >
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
          <p className="rounded-2xl border border-emerald-800/15 bg-white/80 px-6 py-8 text-center text-sm text-stone-600 shadow-sm">
            {cacheMeta
              ? "Your profile will stay here until another game is added."
              : "Analyze games on the home page while signed in, then generate your profile here."}
          </p>
        )}
      </div>
    </main>
  );
}
