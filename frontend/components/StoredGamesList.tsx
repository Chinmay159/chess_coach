"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  deleteStoredGame,
  getGamesMeta,
  importStoredGameToLichess,
  listAllGames,
  listRecentGames,
} from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import {
  clearCachedView,
  isSameMeta,
  readCachedView,
  writeCachedView,
  type ViewCacheMeta,
} from "@/lib/persistedView";
import type { StoredGameListItem } from "@/types/games";

interface StoredGamesListProps {
  refreshKey?: number;
  disabled?: boolean;
  allGames?: boolean;
  allGamesHref?: string;
  allGamesLabel?: string;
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

function getResultTone(result: string | null | undefined, playerColor: string) {
  if (!result || result === "*") {
    return {
      label: "Pending",
      badge: "border-stone-200 bg-stone-100 text-stone-600",
      row: "border-stone-200 bg-stone-50/70 hover:border-stone-300 hover:bg-stone-50",
    };
  }

  const whiteWin = result === "1-0";
  const blackWin = result === "0-1";
  const draw = result === "1/2-1/2";
  const win =
    (playerColor === "white" && whiteWin) || (playerColor === "black" && blackWin);
  const loss =
    (playerColor === "white" && blackWin) || (playerColor === "black" && whiteWin);

  if (draw) {
    return {
      label: "Draw",
      badge: "border-stone-200 bg-stone-100 text-stone-600",
      row: "border-stone-200 bg-stone-50/70 hover:border-stone-300 hover:bg-stone-50",
    };
  }

  if (win) {
    return {
      label: "Win",
      badge: "border-emerald-200 bg-emerald-100 text-emerald-800",
      row: "border-emerald-200 bg-emerald-50/70 hover:border-emerald-300 hover:bg-emerald-50",
    };
  }

  if (loss) {
    return {
      label: "Loss",
      badge: "border-red-200 bg-red-100 text-red-800",
      row: "border-red-200 bg-red-50/80 hover:border-red-300 hover:bg-red-50",
    };
  }

  return {
    label: result,
    badge: "border-stone-200 bg-stone-100 text-stone-600",
    row: "border-stone-200 bg-stone-50/70 hover:border-stone-300 hover:bg-stone-50",
  };
}

function hasPendingResult(games: StoredGameListItem[]) {
  return games.some((game) => !game.result || game.result === "*");
}

function hasPublicIds(games: StoredGameListItem[]) {
  return games.every((game) => typeof game.public_id === "string" && game.public_id.length > 0);
}

export default function StoredGamesList({
  refreshKey = 0,
  disabled,
  allGames = false,
  allGamesHref,
  allGamesLabel,
}: StoredGamesListProps) {
  const { user } = useAuth();
  const [games, setGames] = useState<StoredGameListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [openingOnLichessId, setOpeningOnLichessId] = useState<number | null>(null);
  const [meta, setMeta] = useState<ViewCacheMeta | null>(null);
  const gamesLengthRef = useRef(0);

  useEffect(() => {
    gamesLengthRef.current = games.length;
  }, [games.length]);

  const loadGames = useCallback(async () => {
    if (!user?.id) {
      setGames([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const cacheKey = allGames
        ? `chess-coach:v2:games:all:${user.id}`
        : `chess-coach:v2:games:recent:${user.id}`;
      const cached = readCachedView<StoredGameListItem[]>(cacheKey);
      if (cached) {
        if (hasPublicIds(cached.data)) {
          setGames(cached.data);
          setMeta(cached.meta);
        } else {
          clearCachedView(cacheKey);
        }
      }

      const metaData = await getGamesMeta();
      const nextMeta: ViewCacheMeta = {
        total_games: metaData.total_games,
        latest_game_id: metaData.latest_game_id,
        latest_game_created_at: metaData.latest_game_created_at,
      };
      setMeta(nextMeta);

      if (
        cached &&
        isSameMeta(cached.meta, nextMeta) &&
        !hasPendingResult(cached.data)
      ) {
        setGames(cached.data);
        return;
      }

      const data = allGames ? await listAllGames() : await listRecentGames();
      setGames(data.games);
      writeCachedView(cacheKey, { meta: nextMeta, data: data.games });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load saved games.");
      if (!gamesLengthRef.current) {
        setGames([]);
      }
    } finally {
      setLoading(false);
    }
  }, [allGames, user?.id]);

  useEffect(() => {
    loadGames();
  }, [loadGames, refreshKey]);

  async function handleDelete(event: React.MouseEvent, gameId: string, label: string) {
    event.preventDefault();
    event.stopPropagation();
    if (!window.confirm(`Delete ${label}? This cannot be undone.`)) {
      return;
    }
      const numericId = games.find((game) => game.public_id === gameId)?.id ?? null;
      setDeletingId(numericId);
    try {
      if (!user?.id) {
        throw new Error("Sign in to delete saved games.");
      }
      await deleteStoredGame(gameId);
      setGames((prev) => prev.filter((g) => g.public_id !== gameId));
      if (user?.id && meta) {
        const cacheKey = allGames
          ? `chess-coach:v2:games:all:${user.id}`
          : `chess-coach:v2:games:recent:${user.id}`;
        writeCachedView(cacheKey, {
          meta,
          data: games.filter((g) => g.public_id !== gameId),
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    } finally {
      setDeletingId(null);
    }
  }

  async function handleOpenOnLichess(
    event: React.MouseEvent,
    gameId: string,
    label: string,
  ) {
    event.preventDefault();
    event.stopPropagation();
    const numericId = games.find((game) => game.public_id === gameId)?.id ?? null;
    setOpeningOnLichessId(numericId);
    setError(null);
    try {
      if (!user?.id) {
        throw new Error("Sign in to open saved games.");
      }
      const url = await importStoredGameToLichess(gameId);
      window.open(url, "_blank", "noopener,noreferrer");
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not open ${label} on Lichess.`);
    } finally {
      setOpeningOnLichessId(null);
    }
  }

  return (
    <section className="rounded-2xl border border-emerald-800/15 bg-white/85 p-6 shadow-lg shadow-emerald-950/10">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-stone-800">
          {allGames ? "All games" : "Your recent games"}
        </h2>
        <button
          type="button"
          onClick={loadGames}
          disabled={disabled || loading}
          className="text-xs font-medium text-stone-500 transition hover:text-emerald-800 disabled:opacity-40"
        >
          Refresh
        </button>
      </div>
      <p className="mt-1 text-xs text-stone-500">
        {allGames
          ? "Every stored game saved to your account. Open to review mistakes or delete if you uploaded the wrong PGN."
          : "Up to 5 most recent games saved to your account. Open to review mistakes or delete if you uploaded the wrong PGN."}
      </p>

      {loading && (
        <p className="mt-4 text-sm text-stone-500">Loading saved games...</p>
      )}
      {error && !loading && (
        <p className="mt-4 text-sm text-red-700">{error}</p>
      )}
      {!loading && !error && games.length === 0 && (
        <p className="mt-4 text-sm text-stone-500">
          No saved games yet. Analyze a PGN while signed in to save it here.
        </p>
      )}

      {!loading && games.length > 0 && (
        <ul className="mt-4 space-y-2">
          {games.map((game, index) => {
            const label = `Game ${index + 1}`;
            const matchup = `${game.white} vs ${game.black}`;
            const isDeleting = deletingId === game.id;
            const isOpeningOnLichess = openingOnLichessId === game.id;
            const tone = getResultTone(game.result, game.player_color);

            return (
              <li key={game.id}>
                <Link
                  href={`/games/${game.public_id}`}
                  className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 transition ${tone.row} ${
                    disabled || isDeleting ? "pointer-events-none opacity-50" : ""
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-stone-900">{label}</p>
                    <p className="truncate text-sm text-stone-600">{matchup}</p>
                    <p className="mt-0.5 text-xs text-stone-500">
                      As {game.player_color} · {game.issue_count} issues · {formatDate(game.created_at)}
                    </p>
                  </div>
                  <span
                    className={`shrink-0 rounded-full border px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide ${tone.badge}`}
                  >
                    {tone.label}
                  </span>
                  <button
                    type="button"
                    onClick={(e) => handleOpenOnLichess(e, game.public_id, label)}
                    disabled={disabled || isDeleting || isOpeningOnLichess}
                    className="flex min-w-[104px] shrink-0 items-center justify-center rounded-md border border-blue-600/25 bg-white/70 px-3 py-1.5 text-xs font-semibold text-blue-700 transition hover:bg-blue-50 disabled:opacity-40"
                  >
                    {isOpeningOnLichess ? (
                      <span
                        aria-label="Opening on Lichess"
                        className="h-4 w-4 animate-spin rounded-full border-2 border-blue-200 border-t-blue-700"
                      />
                    ) : (
                      "View on Lichess"
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={(e) => handleDelete(e, game.public_id, label)}
                    disabled={disabled || isDeleting}
                    className="shrink-0 rounded-md border border-red-600/25 bg-white/70 px-3 py-1.5 text-xs font-semibold text-red-700 transition hover:bg-red-50 disabled:opacity-40"
                  >
                    {isDeleting ? "…" : "Delete"}
                  </button>
                </Link>
              </li>
            );
          })}
        </ul>
      )}

      {allGamesHref && !loading && games.length > 0 && (
        <div className="mt-4 border-t border-emerald-900/10 pt-4">
          <Link
            href={allGamesHref}
            className="inline-flex items-center text-sm font-semibold text-emerald-800 transition hover:text-emerald-700"
          >
            {allGamesLabel ?? "See all games"} →
          </Link>
        </div>
      )}
    </section>
  );
}
