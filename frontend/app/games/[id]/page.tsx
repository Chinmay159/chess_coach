"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import AnalysisResults from "@/components/AnalysisResults";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import { useAuth } from "@/components/AuthProvider";
import { getStoredGame } from "@/lib/api";
import type { AnalysisResponse, PlayerColor } from "@/types/analysis";

type ViewState = "loading" | "success" | "error";

export default function StoredGamePage() {
  const params = useParams();
  const gameId = Number(params.id);
  const { user } = useAuth();

  const [view, setView] = useState<ViewState>("loading");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [playerColor, setPlayerColor] = useState<PlayerColor | null>(null);
  const [gameLabel, setGameLabel] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState("");

  const loadGame = useCallback(async () => {
    if (!user?.id) {
      setErrorMessage("Sign in to load this game.");
      setView("error");
      return;
    }

    if (!Number.isFinite(gameId) || gameId <= 0) {
      setErrorMessage("Invalid game ID.");
      setView("error");
      return;
    }

    setView("loading");
    setErrorMessage("");

    try {
      const data = await getStoredGame(gameId);
      setResult({
        summary: data.summary,
        issues: data.issues,
        coaching_notes: data.coaching_notes,
      });
      setPlayerColor(data.player_color);
      setGameLabel(`Game · ${data.summary.white} vs ${data.summary.black}`);
      setView("success");
    } catch (error) {
      setErrorMessage(
        error instanceof Error ? error.message : "Could not load this game.",
      );
      setView("error");
    }
  }, [gameId, user?.id]);

  useEffect(() => {
    loadGame();
  }, [loadGame]);

  return (
    <main className="mx-auto min-h-screen max-w-3xl px-4 py-10 sm:px-6">
      <nav className="mb-8 flex items-center justify-between text-sm">
        <Link href="/" className="font-medium text-stone-600 transition hover:text-emerald-800">
          ← Back to analyze
        </Link>
        <Link
          href="/profile"
          className="font-medium text-stone-600 transition hover:text-emerald-800"
        >
          Player profile →
        </Link>
      </nav>

      <header className="mb-8 text-center">
        <p className="text-sm font-semibold uppercase tracking-wider text-emerald-700">
          Saved game
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-stone-950 sm:text-3xl">
          {view === "success" ? gameLabel : "Review your mistakes"}
        </h1>
        <p className="mt-2 text-sm text-stone-600">
          Analysis from your archive — same view as a fresh import.
        </p>
      </header>

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={loadGame} />
        )}
        {view === "success" && result && playerColor && (
          <AnalysisResults data={result} playerColor={playerColor} />
        )}
      </div>
    </main>
  );
}
