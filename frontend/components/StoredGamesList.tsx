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

const GAMES_PER_PAGE = 5;

interface StoredGamesListProps {
  refreshKey?: number;
  disabled?: boolean;
  allGames?: boolean;
  allGamesHref?: string;
  allGamesLabel?: string;
  title?: string;
  description?: string;
  emptyMessage?: string;
  cacheKeySuffix?: string;
  loadGamesOverride?: () => Promise<StoredGameListItem[]>;
  optimisticGame?: StoredGameListItem | null;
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
      badge: "border-[var(--outline-variant)] bg-[var(--surface-container)] text-[var(--on-surface-variant)]",
      row: "border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] hover:border-[var(--outline)] hover:bg-[var(--surface-container)]",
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
      badge: "border-[var(--outline-variant)] bg-[var(--surface-container)] text-[var(--on-surface-variant)]",
      row: "border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] hover:border-[var(--outline)] hover:bg-[var(--surface-container)]",
    };
  }

  if (win) {
    return {
      label: "Win",
      badge: "border-[var(--win-sage)] bg-[var(--secondary-container)] text-[var(--primary)]",
      row: "border-[var(--win-sage)] bg-[var(--surface-container-lowest)] hover:bg-[var(--surface-container)]",
    };
  }

  if (loss) {
    return {
      label: "Loss",
      badge: "border-[var(--blunder-red)] bg-[var(--surface-container)] text-[var(--blunder-red)]",
      row: "border-[var(--blunder-red)] bg-[var(--surface-container-lowest)] hover:bg-[var(--surface-container)]",
    };
  }

  return {
    label: result,
    badge: "border-[var(--outline-variant)] bg-[var(--surface-container)] text-[var(--on-surface-variant)]",
    row: "border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] hover:border-[var(--outline)] hover:bg-[var(--surface-container)]",
  };
}

function hasPendingResult(games: StoredGameListItem[]) {
  return games.some((game) => !game.result || game.result === "*");
}

function hasPublicIds(games: StoredGameListItem[]) {
  return games.every((game) => typeof game.public_id === "string" && game.public_id.length > 0);
}

function paginationPages(currentPage: number, totalPages: number): (number | "ellipsis")[] {
  if (totalPages <= 5) {
    return Array.from({ length: totalPages }, (_, index) => index + 1);
  }

  if (currentPage <= 3) {
    return [1, 2, 3, "ellipsis", totalPages];
  }

  if (currentPage >= totalPages - 2) {
    return [1, "ellipsis", totalPages - 2, totalPages - 1, totalPages];
  }

  return [1, "ellipsis", currentPage, "ellipsis", totalPages];
}

export default function StoredGamesList({
  refreshKey = 0,
  disabled,
  allGames = false,
  allGamesHref,
  allGamesLabel,
  title,
  description,
  emptyMessage,
  cacheKeySuffix,
  loadGamesOverride,
  optimisticGame,
}: StoredGamesListProps) {
  const { user } = useAuth();
  const [games, setGames] = useState<StoredGameListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [openingOnLichessId, setOpeningOnLichessId] = useState<number | null>(null);
  const [meta, setMeta] = useState<ViewCacheMeta | null>(null);
  const [page, setPage] = useState(1);
  const [pendingDelete, setPendingDelete] = useState<{
    gameId: string;
    label: string;
  } | null>(null);
  const gamesLengthRef = useRef(0);

  useEffect(() => {
    gamesLengthRef.current = games.length;
  }, [games.length]);

  useEffect(() => {
    setPage(1);
  }, [allGames, user?.id]);

  useEffect(() => {
    if (!optimisticGame || allGames || loadGamesOverride) {
      return;
    }
    setGames((current) => {
      if (current.some((game) => game.public_id === optimisticGame.public_id)) {
        return current;
      }
      return [optimisticGame, ...current].slice(0, 5);
    });
  }, [allGames, loadGamesOverride, optimisticGame]);

  const totalPages = allGames ? Math.max(1, Math.ceil(games.length / GAMES_PER_PAGE)) : 1;
  const currentPage = Math.min(page, totalPages);
  const pageStart = allGames ? (currentPage - 1) * GAMES_PER_PAGE : 0;
  const visibleGames = allGames
    ? games.slice(pageStart, pageStart + GAMES_PER_PAGE)
    : games;
  const showingStart = games.length > 0 ? pageStart + 1 : 0;
  const showingEnd = allGames ? Math.min(pageStart + visibleGames.length, games.length) : games.length;
  const pageButtons = paginationPages(currentPage, totalPages);

  const loadGames = useCallback(async () => {
    if (!user?.id) {
      setGames([]);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    let hasUsableCachedGames = false;
    try {
      const cacheKey = allGames
        ? `chess-coach:v2:games:all:${user.id}`
        : `chess-coach:v2:games:recent:${user.id}`;
      const resolvedCacheKey = cacheKeySuffix
        ? `chess-coach:v2:games:${cacheKeySuffix}:${user.id}`
        : cacheKey;
      const cached = readCachedView<StoredGameListItem[]>(resolvedCacheKey);
      if (cached) {
        if (hasPublicIds(cached.data)) {
          hasUsableCachedGames = true;
          setGames(cached.data);
          setMeta(cached.meta);
          setLoading(false);
        } else {
          clearCachedView(resolvedCacheKey);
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

      const nextGames = loadGamesOverride
        ? await loadGamesOverride()
        : (allGames ? await listAllGames() : await listRecentGames()).games;
      setGames(nextGames);
      writeCachedView(resolvedCacheKey, { meta: nextMeta, data: nextGames });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load saved games.");
      if (!gamesLengthRef.current && !hasUsableCachedGames) {
        setGames([]);
      }
    } finally {
      setLoading(false);
    }
  }, [allGames, cacheKeySuffix, loadGamesOverride, user?.id]);

  useEffect(() => {
    loadGames();
  }, [loadGames, refreshKey]);

  async function handleDelete(gameId: string, label: string) {
    setPendingDelete({ gameId, label });
  }

  async function confirmDelete() {
    if (!pendingDelete) {
      return;
    }

    const { gameId } = pendingDelete;
    const numericId = games.find((game) => game.public_id === gameId)?.id ?? null;
    setDeletingId(numericId);
    try {
      if (!user?.id) {
        throw new Error("Sign in to delete saved games.");
      }
      await deleteStoredGame(gameId);
      setGames((prev) => {
        const nextGames = prev.filter((g) => g.public_id !== gameId);
        const nextTotalPages = Math.max(1, Math.ceil(nextGames.length / GAMES_PER_PAGE));
        setPage((prevPage) => Math.min(prevPage, nextTotalPages));
        return nextGames;
      });
      if (user?.id && meta) {
        const cacheKey = allGames
          ? `chess-coach:v2:games:all:${user.id}`
          : `chess-coach:v2:games:recent:${user.id}`;
        const resolvedCacheKey = cacheKeySuffix
          ? `chess-coach:v2:games:${cacheKeySuffix}:${user.id}`
          : cacheKey;
        writeCachedView(resolvedCacheKey, {
          meta,
          data: games.filter((g) => g.public_id !== gameId),
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed.");
    } finally {
      setDeletingId(null);
      setPendingDelete(null);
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
    <section className="premium-panel rounded-2xl p-6">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-semibold text-[var(--on-surface)]">
          {title ?? (allGames ? "All games" : "Your recent games")}
        </h2>
        <button
          type="button"
          onClick={loadGames}
          disabled={disabled || loading}
          className="text-xs font-medium text-[var(--on-surface-variant)] transition hover:text-[var(--primary)] disabled:opacity-40"
        >
          Refresh
        </button>
      </div>
      <p className="mt-1 text-xs text-[var(--on-surface-variant)]">
        {description ??
        (allGames
          ? "Every stored game saved to your account. Open to review mistakes or delete if you uploaded the wrong PGN."
          : "Up to 5 most recent games saved to your account. Open to review mistakes or delete if you uploaded the wrong PGN.")}
      </p>

      {loading && (
        <p className="mt-4 text-sm text-[var(--on-surface-variant)]">Loading saved games...</p>
      )}
      {error && !loading && (
        <p className="mt-4 text-sm text-[var(--blunder-red)]">{error}</p>
      )}
      {!loading && !error && games.length === 0 && (
        <p className="mt-4 text-sm text-[var(--on-surface-variant)]">
          {emptyMessage ?? "No saved games yet. Analyze a PGN while signed in to save it here."}
        </p>
      )}

      {!loading && games.length > 0 && (
        <ul className="mt-4 space-y-2">
          {visibleGames.map((game, index) => {
            const label = `Game ${pageStart + index + 1}`;
            const matchup = `${game.white} vs ${game.black}`;
            const isDeleting = deletingId === game.id;
            const isOpeningOnLichess = openingOnLichessId === game.id;
            const tone = getResultTone(game.result, game.player_color);

            return (
              <li key={game.id}>
                <Link
                  href={`/games/detail?id=${encodeURIComponent(game.public_id)}`}
                  className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 transition ${tone.row} ${
                    disabled || isDeleting ? "pointer-events-none opacity-50" : ""
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-[var(--on-surface)]">{label}</p>
                    <p className="truncate text-sm text-[var(--on-surface-variant)]">{matchup}</p>
                    <p className="mt-0.5 text-xs text-[var(--on-surface-variant)]">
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
                    className="flex min-w-[104px] shrink-0 items-center justify-center rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-1.5 text-xs font-semibold text-[var(--secondary)] transition hover:border-[var(--primary)] hover:text-[var(--primary)] disabled:opacity-40"
                  >
                    {isOpeningOnLichess ? (
                      <span
                        aria-label="Opening on Lichess"
                        className="h-4 w-4 animate-spin rounded-full border-2 border-[var(--outline-variant)] border-t-[var(--primary)]"
                      />
                    ) : (
                      "View on Lichess"
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      handleDelete(game.public_id, label);
                    }}
                    disabled={disabled || isDeleting}
                    className="shrink-0 rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-1.5 text-xs font-semibold text-[var(--blunder-red)] transition hover:border-[var(--blunder-red)] hover:bg-[var(--surface-container)] disabled:opacity-40"
                  >
                    {isDeleting ? "…" : "Delete"}
                  </button>
                </Link>
              </li>
            );
          })}
        </ul>
      )}

      {allGames && !loading && !error && games.length > GAMES_PER_PAGE && (
        <div className="mt-4 flex flex-col gap-3 border-t border-[var(--outline-variant)] pt-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs font-medium text-[var(--on-surface-variant)]">
            Showing {showingStart} to {showingEnd} of {games.length} games
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setPage((prev) => Math.max(1, prev - 1))}
              disabled={currentPage === 1}
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-30"
              aria-label="Previous games page"
            >
              <span className="material-symbols-outlined text-[18px]">chevron_left</span>
            </button>
            {pageButtons.map((pageItem, index) =>
              pageItem === "ellipsis" ? (
                <span
                  key={`ellipsis-${index}`}
                  className="px-1 text-sm text-[var(--on-surface-variant)]"
                  aria-hidden="true"
                >
                  ...
                </span>
              ) : (
                <button
                  key={pageItem}
                  type="button"
                  onClick={() => setPage(pageItem)}
                  className={`h-9 min-w-9 rounded-md px-3 text-sm font-semibold transition ${
                    pageItem === currentPage
                      ? "bg-[var(--primary)] text-[var(--on-primary)]"
                      : "text-[var(--on-surface-variant)] hover:bg-[var(--surface-container)] hover:text-[var(--primary)]"
                  }`}
                  aria-current={pageItem === currentPage ? "page" : undefined}
                >
                  {pageItem}
                </button>
              ),
            )}
            <button
              type="button"
              onClick={() => setPage((prev) => Math.min(totalPages, prev + 1))}
              disabled={currentPage === totalPages}
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)] disabled:cursor-not-allowed disabled:opacity-30"
              aria-label="Next games page"
            >
              <span className="material-symbols-outlined text-[18px]">chevron_right</span>
            </button>
          </div>
        </div>
      )}

      {allGamesHref && !loading && games.length > 0 && (
        <div className="mt-4 border-t border-[var(--outline-variant)] pt-4">
          <Link
            href={allGamesHref}
            className="inline-flex items-center text-sm font-semibold text-[var(--primary)] transition hover:opacity-80"
          >
            {allGamesLabel ?? "See all games"} →
          </Link>
        </div>
      )}

      {pendingDelete && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 px-4 backdrop-blur-[2px]">
          <div className="premium-panel w-full max-w-md rounded-2xl p-6 shadow-2xl">
            <p className="text-sm font-semibold uppercase tracking-wider text-[var(--primary)]">
              Confirm delete
            </p>
            <h3 className="mt-3 text-xl font-bold text-[var(--on-surface)]">
              Delete {pendingDelete.label}?
            </h3>
            <p className="mt-2 text-sm leading-6 text-[var(--on-surface-variant)]">
              This removes the saved game from your account and cannot be undone.
            </p>

            <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-end">
              <button
                type="button"
                onClick={() => setPendingDelete(null)}
                className="inline-flex min-h-12 items-center justify-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-3 text-sm font-bold text-[var(--on-surface)] transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void confirmDelete()}
                disabled={deletingId !== null}
                className="inline-flex min-h-12 items-center justify-center rounded-lg bg-[var(--blunder-red)] px-5 py-3 text-sm font-bold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {deletingId !== null ? "Deleting..." : "Delete game"}
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
