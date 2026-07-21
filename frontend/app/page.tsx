"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import AnalysisResults from "@/components/AnalysisResults";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import StoredGamesList from "@/components/StoredGamesList";
import UploadForm from "@/components/UploadForm";
import { analyzePgnFile } from "@/lib/api";
import type { AnalysisResponse, PlayerColor } from "@/types/analysis";
import type { StoredGameListItem } from "@/types/games";

type ViewState = "idle" | "loading" | "success" | "error";

export default function HomePage() {
  const [view, setView] = useState<ViewState>("idle");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [playerColor, setPlayerColor] = useState<PlayerColor | null>(null);
  const [gamesRefreshKey, setGamesRefreshKey] = useState(0);
  const [optimisticGame, setOptimisticGame] = useState<StoredGameListItem | null>(null);

  const handleAnalyze = useCallback(async (file: File, color: PlayerColor) => {
    setPlayerColor(color);
    setView("loading");
    setErrorMessage("");
    setResult(null);

    try {
      const data = await analyzePgnFile(file, color);
      setResult(data);
      if (data.stored_game_id && data.stored_game_public_id) {
        setOptimisticGame({
          id: data.stored_game_id,
          public_id: data.stored_game_public_id,
          player_color: color,
          white: data.summary.white,
          black: data.summary.black,
          result: data.summary.result,
          total_moves: data.summary.total_moves,
          issue_count: data.issues.length,
          created_at: new Date().toISOString(),
        });
      }
      setView("success");
      setGamesRefreshKey((k) => k + 1);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Unexpected error during analysis.";
      setErrorMessage(message);
      setView("error");
    }
  }, []);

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
          optimisticGame={optimisticGame}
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
