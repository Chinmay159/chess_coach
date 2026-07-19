"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useMemo } from "react";

import StoredGamesList from "@/components/StoredGamesList";
import { listGamesByMotif } from "@/lib/api";
import {
  ADVANCED_MOTIF_LABELS,
  isAdvancedTacticalMotifKey,
  isTacticalMotifKey,
  MOTIF_LABELS,
} from "@/lib/tacticalMotifs";

export default function MotifGamesPage() {
  const params = useParams();
  const rawMotif = Array.isArray(params.motif) ? params.motif[0] : params.motif;
  const motif = useMemo<string | null>(() => {
    return rawMotif && (isTacticalMotifKey(rawMotif) || isAdvancedTacticalMotifKey(rawMotif))
      ? rawMotif
      : null;
  }, [rawMotif]);

  const loadMotifGames = useCallback(async () => {
    if (!motif) {
      throw new Error("This tactic motif is not supported.");
    }
    const data = await listGamesByMotif(motif);
    return data.games;
  }, [motif]);

  const label =
    motif && isTacticalMotifKey(motif)
      ? MOTIF_LABELS[motif]
      : motif && isAdvancedTacticalMotifKey(motif)
        ? ADVANCED_MOTIF_LABELS[motif]
        : "Tactic";

  return (
    <main className="page-shell">
      <nav className="mb-8">
        <Link
          href="/behavior"
          className="text-sm font-medium text-[var(--on-surface-variant)] transition hover:text-[var(--primary)]"
        >
          ← Back to play style
        </Link>
      </nav>

      <header className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
          Tactical Motif
        </p>
        <h1 className="font-display mt-2 text-4xl font-bold text-[var(--primary)]">
          {label} games
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--on-surface-variant)]">
          Games where your analysis flagged at least one {label.toLowerCase()} issue.
        </p>
      </header>

      <StoredGamesList
        allGames
        cacheKeySuffix={motif ? `motif:${motif}` : "motif:unsupported"}
        description={`Every stored game with at least one ${label.toLowerCase()} flag. Open to review the mistake, delete mistaken uploads, or send it to Lichess.`}
        emptyMessage={`No stored games currently have a ${label.toLowerCase()} flag.`}
        loadGamesOverride={loadMotifGames}
        title={`${label} games`}
      />
    </main>
  );
}
