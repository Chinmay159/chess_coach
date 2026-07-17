"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import {
  deleteStoredGame,
  importStoredGameToLichess,
  listRecentGames,
} from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import type { StoredGameListItem } from "@/types/games";

interface StoredGamesListProps {
  refreshKey?: number;
  disabled?: boolean;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export default function StoredGamesList({ refreshKey = 0, disabled }: StoredGamesListProps) {
  const { user } = useAuth();
  const [games, setGames] = useState<StoredGameListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const loadGames = useCallback(async () => {
    if (!user?.id) {
      setGames([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const data = await listRecentGames();
      setGames(data.games);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load saved games.");
      setGames([]);
    } finally {
      setLoading(false);
    }
  }, [user?.id]);

  useEffect(() => {
    loadGames();
  }, [loadGames, refreshKey]);

  async function handleDelete(event: React.MouseEvent, gameId: number, label: string) {
    event.preventDefault();
    event.stopPropagation();
    if (!window.confirm(`Delete ${label}? This cannot be undone.`)) {
      return;
    }
    setDeletingId(gameId);
    try {
      if (!user?.id) {
        throw new Error("Sign in to delete saved games.");
      }
      await deleteStoredGame(gameId);
      setGames((prev) => prev.filter((g) => g.id !== gameId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    } finally {
      setDeletingId(null);
    }
  }

  async function handleOpenOnLichess(
    event: React.MouseEvent,
    gameId: number,
    label: string,
  ) {
    event.preventDefault();
    event.stopPropagation();
    try {
      if (!user?.id) {
        throw new Error("Sign in to open saved games.");
      }
      const url = await importStoredGameToLichess(gameId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not open ${label} on Lichess.`);
    }
  }

  return (
    <section className="rounded-xl border border-slate-700/60 bg-slate-900/40 p-6">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium text-slate-200">Your recent games</h2>
        <button
          type="button"
          onClick={loadGames}
          disabled={disabled || loading}
          className="text-xs text-slate-500 transition hover:text-emerald-400 disabled:opacity-40"
        >
          Refresh
        </button>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Up to 5 most recent games saved to your account. Open to review mistakes or
        delete if you uploaded the wrong PGN.
      </p>

      {loading && (
        <p className="mt-4 text-sm text-slate-500">Loading saved games…</p>
      )}
      {error && !loading && (
        <p className="mt-4 text-sm text-red-300">{error}</p>
      )}
      {!loading && !error && games.length === 0 && (
        <p className="mt-4 text-sm text-slate-500">
          No saved games yet. Analyze a PGN while signed in to save it here.
        </p>
      )}

      {!loading && games.length > 0 && (
        <ul className="mt-4 space-y-2">
          {games.map((game, index) => {
            const label = `Game ${index + 1}`;
            const matchup = `${game.white} vs ${game.black}`;
            const isDeleting = deletingId === game.id;

            return (
              <li key={game.id}>
                <Link
                  href={`/games/${game.id}`}
                  className={`flex items-center justify-between gap-3 rounded-lg border border-slate-700/50 bg-slate-950/40 px-4 py-3 transition hover:border-emerald-500/40 hover:bg-slate-900/60 ${
                    disabled || isDeleting ? "pointer-events-none opacity-50" : ""
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-slate-100">{label}</p>
                    <p className="truncate text-sm text-slate-400">{matchup}</p>
                    <p className="mt-0.5 text-xs text-slate-500">
                      As {game.player_color} · {game.issue_count} issues ·{" "}
                      {formatDate(game.created_at)}
                      {game.result ? ` · ${game.result}` : ""}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => handleOpenOnLichess(e, game.id, label)}
                    disabled={disabled || isDeleting}
                    className="shrink-0 rounded-md border border-sky-500/30 px-3 py-1.5 text-xs font-medium text-sky-300 transition hover:bg-sky-500/10 disabled:opacity-40"
                  >
                    View on Lichess
                  </button>
                  <button
                    type="button"
                    onClick={(e) => handleDelete(e, game.id, label)}
                    disabled={disabled || isDeleting}
                    className="shrink-0 rounded-md border border-red-500/30 px-3 py-1.5 text-xs font-medium text-red-300 transition hover:bg-red-500/10 disabled:opacity-40"
                  >
                    {isDeleting ? "…" : "Delete"}
                  </button>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
