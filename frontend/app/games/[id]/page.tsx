"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import AnalysisResults from "@/components/AnalysisResults";
import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import { useAuth } from "@/components/AuthProvider";
import { getStoredGame, importStoredGameToLichess } from "@/lib/api";
import type { AnalysisResponse, PlayerColor } from "@/types/analysis";

type ViewState = "loading" | "success" | "error";

export default function StoredGamePage() {
  const params = useParams();
  const gameId = Array.isArray(params.id) ? params.id[0] : params.id;
  const { user } = useAuth();

  const [view, setView] = useState<ViewState>("loading");
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [playerColor, setPlayerColor] = useState<PlayerColor | null>(null);
  const [gameLabel, setGameLabel] = useState<string>("");
  const [errorMessage, setErrorMessage] = useState("");
  const [lichessError, setLichessError] = useState("");
  const [openingOnLichess, setOpeningOnLichess] = useState(false);

  const resultTone = (() => {
    if (!result || !playerColor) {
      return null;
    }
    const summaryResult = result.summary.result;
    if (!summaryResult || summaryResult === "*") {
      return { label: "Pending", className: "border-[var(--outline-variant)] bg-[var(--surface-container)] text-[var(--on-surface-variant)]" };
    }
    const whiteWin = summaryResult === "1-0";
    const blackWin = summaryResult === "0-1";
    const draw = summaryResult === "1/2-1/2";
    const win =
      (playerColor === "white" && whiteWin) || (playerColor === "black" && blackWin);
    const loss =
      (playerColor === "white" && blackWin) || (playerColor === "black" && whiteWin);
    if (draw) {
      return { label: "Draw", className: "border-[var(--outline-variant)] bg-[var(--surface-container)] text-[var(--on-surface-variant)]" };
    }
    if (win) {
      return { label: "Win", className: "border-[var(--win-sage)] bg-[var(--secondary-container)] text-[var(--primary)]" };
    }
    if (loss) {
      return { label: "Loss", className: "border-[var(--blunder-red)] bg-[var(--surface-container)] text-[var(--blunder-red)]" };
    }
    return { label: summaryResult, className: "border-[var(--outline-variant)] bg-[var(--surface-container)] text-[var(--on-surface-variant)]" };
  })();

  const loadGame = useCallback(async () => {
    if (!user?.id) {
      setErrorMessage("Sign in to load this game.");
      setView("error");
      return;
    }

    if (!gameId || typeof gameId !== "string") {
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
        highlights: data.highlights ?? [],
        tactical_events: data.tactical_events ?? [],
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

  async function handleOpenOnLichess() {
    if (!user?.id) {
      setLichessError("Sign in to open saved games.");
      return;
    }

    if (!gameId || typeof gameId !== "string") {
      setLichessError("Invalid game ID.");
      return;
    }

    setOpeningOnLichess(true);
    setLichessError("");
    try {
      const url = await importStoredGameToLichess(gameId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (error) {
      setLichessError(
        error instanceof Error ? error.message : "Could not open this game on Lichess.",
      );
    } finally {
      setOpeningOnLichess(false);
    }
  }

  return (
    <main className="mx-auto min-h-screen max-w-3xl px-4 py-10 sm:px-6">
      <nav className="mb-8 flex items-center justify-between text-sm">
        <Link href="/" className="font-medium text-[var(--on-surface-variant)] transition hover:text-[var(--primary)]">
          ← Back to analyze
        </Link>
        <Link
          href="/profile"
          className="font-medium text-[var(--on-surface-variant)] transition hover:text-[var(--primary)]"
        >
          Player profile →
        </Link>
      </nav>

      <header className="mb-8 text-center">
        <p className="text-sm font-semibold uppercase tracking-wider text-[var(--primary)]">
          Saved game
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-[var(--on-surface)] sm:text-3xl">
          {view === "success" ? gameLabel : "Review your mistakes"}
        </h1>
        <p className="mt-2 text-sm text-[var(--on-surface-variant)]">
          Analysis from your archive — same view as a fresh import.
        </p>
        {view === "success" && (
          <div className="mt-4 flex flex-col items-center justify-center gap-3 sm:flex-row">
            {resultTone && (
              <span
                className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-wide ${resultTone.className}`}
              >
                {resultTone.label}
              </span>
            )}
            <button
              type="button"
              onClick={handleOpenOnLichess}
              disabled={openingOnLichess}
              className="flex min-w-[132px] items-center justify-center rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-1.5 text-xs font-semibold text-[var(--secondary)] transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-40"
            >
              {openingOnLichess ? (
                <span
                  aria-label="Opening on Lichess"
                  className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--outline-variant)] border-t-[var(--primary)]"
                />
              ) : (
                "View on Lichess"
              )}
            </button>
          </div>
        )}
        {lichessError && (
          <p className="mt-3 text-sm text-[var(--blunder-red)]">{lichessError}</p>
        )}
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
