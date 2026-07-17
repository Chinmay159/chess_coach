"use client";

import Link from "next/link";
import { useCallback, useState } from "react";

import AnalysisResults from "@/components/AnalysisResults";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import StoredGamesList from "@/components/StoredGamesList";
import UploadForm from "@/components/UploadForm";
import UserIdField from "@/components/UserIdField";
import { analyzePgnFile } from "@/lib/api";
import { getUserId } from "@/lib/userId";
import type { AnalysisResponse, PlayerColor } from "@/types/analysis";

type ViewState = "idle" | "loading" | "success" | "error";

export default function HomePage() {
  const [view, setView] = useState<ViewState>("idle");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [playerColor, setPlayerColor] = useState<PlayerColor | null>(null);
  const [gamesRefreshKey, setGamesRefreshKey] = useState(0);

  const handleAnalyze = useCallback(async (file: File, color: PlayerColor) => {
    setPlayerColor(color);
    setView("loading");
    setErrorMessage("");
    setResult(null);

    try {
      const data = await analyzePgnFile(file, color, getUserId());
      setResult(data);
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
    <main className="mx-auto min-h-screen max-w-3xl px-4 py-12 sm:px-6">
      <nav className="mb-8 flex justify-end gap-4 text-sm">
        <Link
          href="/behavior"
          className="text-slate-400 transition hover:text-emerald-400"
        >
          Play style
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
          Learn from your games
        </h1>
        <p className="mx-auto mt-3 max-w-lg text-slate-400">
          Upload a PGN file to see inaccuracies, mistakes, and blunders — with the
          engine&apos;s best moves in plain terms.
        </p>
      </header>

      <div className="space-y-4">
        <UserIdField
          disabled={view === "loading"}
          onUserIdChange={() => setGamesRefreshKey((k) => k + 1)}
        />
        <StoredGamesList
          refreshKey={gamesRefreshKey}
          disabled={view === "loading"}
        />
        <UploadForm onAnalyze={handleAnalyze} disabled={view === "loading"} />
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
