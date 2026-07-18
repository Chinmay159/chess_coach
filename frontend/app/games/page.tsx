"use client";

import StoredGamesList from "@/components/StoredGamesList";

export default function GamesPage() {
  return (
    <main className="page-shell">
      <header className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
          My Games
        </p>
        <h1 className="font-display mt-2 text-4xl font-bold text-[var(--primary)]">
          Game archive
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--on-surface-variant)]">
          A complete archive of every stored game. Open any game to review its critical
          moments, or send it to Lichess if you want to explore further.
        </p>
      </header>

      <StoredGamesList allGames />
    </main>
  );
}
