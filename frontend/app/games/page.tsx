"use client";

import Link from "next/link";

import StoredGamesList from "@/components/StoredGamesList";

export default function GamesPage() {
  return (
    <main className="mx-auto min-h-screen max-w-4xl px-4 py-10 sm:px-6">
      <nav className="mb-8 flex items-center justify-between text-sm">
        <Link href="/" className="font-medium text-stone-600 transition hover:text-emerald-800">
          ← Analyze games
        </Link>
        <Link
          href="/profile"
          className="font-medium text-stone-600 transition hover:text-emerald-800"
        >
          Player profile →
        </Link>
      </nav>

      <header className="mb-10 text-center">
        <p className="text-sm font-semibold uppercase tracking-wider text-emerald-700">
          Chess Coach
        </p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-stone-950 sm:text-4xl">
          All games
        </h1>
        <p className="mx-auto mt-3 max-w-lg text-stone-600">
          A complete archive of every stored game. Open any game to review its critical
          moments, or send it to Lichess if you want to explore further.
        </p>
      </header>

      <StoredGamesList allGames />
    </main>
  );
}
