"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import AnalysisResults from "@/components/AnalysisResults";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import StoredGamesList from "@/components/StoredGamesList";
import UploadForm from "@/components/UploadForm";
import { useAuth } from "@/components/AuthProvider";
import {
  analyzeBehavior,
  analyzePgnFile,
  generatePlayerProfile,
  getGamesMeta,
  listAllGames,
  listRecentGames,
} from "@/lib/api";
import { writeCachedView, type ViewCacheMeta } from "@/lib/persistedView";
import type { AnalysisResponse, PlayerColor } from "@/types/analysis";

type ViewState = "idle" | "loading" | "success" | "error";
const PROFILE_CACHE_PREFIX = "chess-coach:v3:profile";

export default function HomePage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [playerColor, setPlayerColor] = useState<PlayerColor | null>(null);
  const [gamesRefreshKey, setGamesRefreshKey] = useState(0);

  const refreshDerivedViews = useCallback(async () => {
    const userId = user?.id;
    if (!userId) {
      return;
    }

    const meta = await getGamesMeta();
    const nextMeta: ViewCacheMeta = {
      total_games: meta.total_games,
      latest_game_id: meta.latest_game_id,
      latest_game_created_at: meta.latest_game_created_at,
    };
    const [profile, behavior, recentGames, allGames] = await Promise.all([
      generatePlayerProfile(),
      analyzeBehavior(),
      listRecentGames(),
      listAllGames(),
    ]);

    writeCachedView(`${PROFILE_CACHE_PREFIX}:${userId}`, {
      meta: nextMeta,
      data: profile,
    });
    writeCachedView(`chess-coach:v5:behavior:${userId}`, {
      meta: nextMeta,
      data: behavior,
    });
    writeCachedView(`chess-coach:v2:games:recent:${userId}`, {
      meta: nextMeta,
      data: recentGames.games,
    });
    writeCachedView(`chess-coach:v2:games:all:${userId}`, {
      meta: nextMeta,
      data: allGames.games,
    });
  }, [user?.id]);

  const handleAnalyze = useCallback(async (file: File, color: PlayerColor) => {
    setPlayerColor(color);
    setView("loading");
    setErrorMessage("");
    setResult(null);

    try {
      const data = await analyzePgnFile(file, color);
      setResult(data);
      setView("success");
      setGamesRefreshKey((k) => k + 1);
      void refreshDerivedViews().catch(() => {
        // Profile and play-style pages will retry automatically when opened.
      });
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Unexpected error during analysis.";
      setErrorMessage(message);
      setView("error");
    }
  }, [refreshDerivedViews]);

  const handleRetry = useCallback(() => {
    setView("idle");
    setErrorMessage("");
  }, []);

  return (
    <main className="page-shell">
      <section className="premium-panel relative mb-8 overflow-hidden rounded-2xl p-6 sm:p-8 lg:p-10">
        <div className="relative z-10 max-w-2xl">
          <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
            Analyze
          </p>
          <h1 className="font-display mt-3 text-4xl font-bold text-[var(--primary)] sm:text-5xl">
            Learn from your games
          </h1>
          <p className="mt-4 max-w-xl text-base leading-7 text-[var(--on-surface-variant)]">
            Upload a PGN file to see inaccuracies, mistakes, and blunders with the
            engine&apos;s best moves in plain terms.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              href="/games"
              className="inline-flex items-center gap-2 rounded-lg bg-[var(--secondary-container)] px-4 py-2 text-sm font-bold text-[var(--primary)] transition hover:bg-[#bac9d3]"
            >
              <span className="material-symbols-outlined text-xl">sports_esports</span>
              My Games
            </Link>
            <Link
              href="/behavior"
              className="inline-flex items-center gap-2 rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-2 text-sm font-bold text-[var(--on-surface-variant)] transition hover:text-[var(--primary)]"
            >
              <span className="material-symbols-outlined text-xl">psychology</span>
              Play Style
            </Link>
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(340px,420px)]">
        <UploadForm onAnalyze={handleAnalyze} disabled={view === "loading"} />
        <StoredGamesList
          refreshKey={gamesRefreshKey}
          disabled={view === "loading"}
          allGamesHref="/games"
          allGamesLabel="See all games"
        />
      </div>

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && result && playerColor && (
          <AnalysisResults data={result} playerColor={playerColor} />
        )}
      </div>
    </main>
  );
}
