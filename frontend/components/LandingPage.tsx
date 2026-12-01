"use client";

import { useEffect, useState } from "react";

import SecondMoveLogo from "@/components/SecondMoveLogo";

type AuthMode = "signin" | "signup";

interface LandingPageProps {
  onAuthenticate: (mode: AuthMode) => void;
}

// The position in the landing mockup and the supplied screenshot: White to play Nd5+.
const board = [
  "", "", "", "", "", "", "", "",
  "", "", "", "n", "k", "p", "", "p",
  "p", "r", "", "", "", "p", "", "",
  "", "", "p", "", "", "", "", "",
  "", "", "", "", "", "N", "", "",
  "", "", "P", "", "", "", "P", "",
  "P", "P", "", "", "", "P", "", "P",
  "", "", "", "", "K", "", "", "R",
];
const pieceGlyphs: Record<string, string> = {
  k: "♚", n: "♞", p: "♟", r: "♜",
  K: "♚", N: "♞", P: "♟", R: "♜",
};

function ThemeToggle() {
  const [darkMode, setDarkMode] = useState(false);

  useEffect(() => {
    setDarkMode(document.documentElement.classList.contains("dark"));
  }, []);

  function toggleTheme() {
    const nextDarkMode = !darkMode;
    setDarkMode(nextDarkMode);
    document.documentElement.classList.toggle("dark", nextDarkMode);
    window.localStorage.setItem("secondmove:theme", nextDarkMode ? "dark" : "light");
  }

  return (
    <button
      type="button"
      onClick={toggleTheme}
      className="flex h-10 w-10 items-center justify-center rounded-full text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container-high)] hover:text-[var(--primary)]"
      aria-label={darkMode ? "Use light mode" : "Use dark mode"}
      title={darkMode ? "Use light mode" : "Use dark mode"}
    >
      <span className="material-symbols-outlined text-xl">
        {darkMode ? "light_mode" : "dark_mode"}
      </span>
    </button>
  );
}

function PrimaryButton({
  children,
  onClick,
  className = "",
}: {
  children: React.ReactNode;
  onClick: () => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`inline-flex items-center justify-center gap-2 rounded-xl bg-[var(--primary)] px-5 py-3 text-sm font-bold text-[var(--on-primary)] shadow-lg shadow-emerald-950/15 transition hover:-translate-y-0.5 hover:bg-[var(--primary-container)] ${className}`}
    >
      {children}
    </button>
  );
}

function AnalysisPreview() {
  return (
    <div className="overflow-hidden rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] shadow-2xl shadow-emerald-950/15">
      <div className="flex items-center justify-between border-b border-[var(--outline-variant)] px-4 py-3 text-xs font-bold text-[var(--on-surface)]">
        <span className="flex items-center gap-2">
          <span className="material-symbols-outlined text-lg text-[var(--primary)]">analytics</span>
          Game Review
        </span>
        <span className="flex gap-1" aria-hidden="true">
          <i className="h-1.5 w-1.5 rounded-full bg-[var(--outline)]" />
          <i className="h-1.5 w-1.5 rounded-full bg-[var(--outline)]" />
          <i className="h-1.5 w-1.5 rounded-full bg-[var(--outline)]" />
        </span>
      </div>
      <div className="p-4">
        <div className="grid grid-cols-[10px_1fr] gap-2">
          <div className="overflow-hidden rounded-full bg-[#f2f0e8]">
            <div className="h-[38%] bg-[#30372d]" />
          </div>
          <div className="relative grid aspect-square grid-cols-8 overflow-hidden rounded-lg" role="img" aria-label="White knight on f4 can move to d5 with check, forking the black king on e7 and rook on b6">
            {board.map((piece, index) => {
              const row = Math.floor(index / 8);
              const col = index % 8;
              const light = (row + col) % 2 === 0;
              return (
                <span
                  key={index}
                  className={`relative flex items-center justify-center font-['DejaVu_Sans','Segoe_UI_Symbol',serif] text-[clamp(20px,4.5vw,48px)] leading-none ${
                    light ? "bg-[#f0d9b5]" : "bg-[#b58863]"
                  }`}
                >
                  {piece && (
                    <span className={piece === piece.toUpperCase() ? "text-[#fffdf5] [-webkit-text-stroke:1.3px_#111] [paint-order:stroke_fill]" : "text-black"}>
                      {pieceGlyphs[piece]}
                    </span>
                  )}
                  {col === 7 && <span className="absolute right-1 top-0.5 font-sans text-[clamp(9px,1.4vw,14px)] font-bold text-[#f0d9b5]">{8 - row}</span>}
                  {row === 7 && <span className="absolute bottom-0.5 left-1 font-sans text-[clamp(9px,1.4vw,14px)] font-bold text-[#805b40]">{"abcdefgh"[col]}</span>}
                </span>
              );
            })}
            <svg className="pointer-events-none absolute inset-0 h-full w-full" viewBox="0 0 800 880" aria-hidden="true">
              <defs>
                <marker id="landing-move-arrow" markerWidth="5" markerHeight="5" refX="3" refY="2" orient="auto">
                  <path d="M0 0 4 2 0 4Z" fill="#6a9b53" />
                </marker>
              </defs>
              <path d="M550 450 350 350" stroke="#6a9b53" strokeWidth="20" strokeLinecap="round" opacity=".9" fill="none" markerEnd="url(#landing-move-arrow)" />
            </svg>
          </div>
        </div>
        <div className="mt-3 rounded-xl border border-[color-mix(in_srgb,var(--primary)_35%,var(--outline-variant))] bg-[color-mix(in_srgb,var(--primary)_9%,var(--surface-container-lowest))] p-4">
          <p className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.12em] text-[var(--primary)]">
            <span className="material-symbols-outlined text-base">lightbulb</span>
            SecondMove insight
          </p>
          <h3 className="mt-2 font-display text-lg font-bold text-[var(--on-surface)]">
            One move. Two threats.
          </h3>
          <p className="mt-1 text-xs leading-5 text-[var(--on-surface-variant)]">
            Nd5+ forks the king and rook. Look for forcing moves before you commit to your next move.
          </p>
        </div>
      </div>
    </div>
  );
}

export default function LandingPage({ onAuthenticate }: LandingPageProps) {
  return (
    <div className="min-h-screen bg-[var(--surface)] text-[var(--on-surface)]">
      <header className="sticky top-0 z-40 border-b border-[var(--outline-variant)] bg-[color-mix(in_srgb,var(--surface)_92%,transparent)] backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <a href="#top" aria-label="SecondMove home">
            <SecondMoveLogo compact />
          </a>
          <nav
            className="hidden items-center gap-7 text-sm font-semibold text-[var(--on-surface-variant)] md:flex"
            aria-label="Landing page"
          >
            <a
              className="transition hover:text-[var(--primary)]"
              href="#analysis"
            >
              Analysis
            </a>
            <a
              className="transition hover:text-[var(--primary)]"
              href="#profile"
            >
              Player profile
            </a>
            <a className="transition hover:text-[var(--primary)]" href="#coach">
              Coach
            </a>
            <a
              className="transition hover:text-[var(--primary)]"
              href="#how-it-works"
            >
              How it works
            </a>
          </nav>
          <div className="flex items-center gap-1 sm:gap-2">
            <ThemeToggle />
            <button
              type="button"
              onClick={() => onAuthenticate("signin")}
              className="rounded-lg px-3 py-2 text-sm font-bold text-[var(--on-surface)] transition hover:bg-[var(--surface-container-high)] sm:px-4"
            >
              Log in
            </button>
            <PrimaryButton
              onClick={() => onAuthenticate("signup")}
              className="px-3 py-2 sm:px-4"
            >
              Sign up
            </PrimaryButton>
          </div>
        </div>
      </header>

      <main id="top">
        <section className="mx-auto grid min-h-[calc(100vh-4rem)] max-w-7xl items-center gap-12 px-4 py-14 sm:px-6 lg:grid-cols-[1fr_0.92fr] lg:px-8 lg:py-20">
          <div className="max-w-2xl">
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--primary)]">
              Chess analysis built around your games
            </p>
            <h1 className="mt-5 font-display text-5xl font-bold leading-[1.02] tracking-[-0.045em] text-[var(--on-surface)] sm:text-6xl lg:text-7xl">
              Don&apos;t just play chess.{" "}
              <span className="text-[var(--primary)]">Understand it.</span>
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-8 text-[var(--on-surface-variant)]">
              Upload your games, review mistakes with engine analysis, and see
              the patterns in how you play.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <PrimaryButton
                onClick={() => onAuthenticate("signin")}
                className="px-6 py-3.5 text-base"
              >
                Analyze a game
                <span className="material-symbols-outlined text-xl">
                  arrow_forward
                </span>
              </PrimaryButton>
              <button
                type="button"
                onClick={() =>
                  document
                    .getElementById("analysis")
                    ?.scrollIntoView({ behavior: "smooth" })
                }
                className="inline-flex items-center justify-center rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-6 py-3.5 text-base font-bold text-[var(--on-surface)] transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
              >
                See what it does
              </button>
            </div>
          </div>
          <AnalysisPreview />
        </section>

        <section
          id="analysis"
          className="border-y border-[var(--outline-variant)] bg-[var(--surface-container-low)]"
        >
          <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-20 sm:px-6 lg:grid-cols-2 lg:px-8">
            <div className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 shadow-lg">
              <div className="flex items-center justify-between border-b border-[var(--outline-variant)] pb-4">
                <h3 className="font-display text-lg font-bold">
                  Recurring tactical patterns
                </h3>
                <span className="material-symbols-outlined text-[var(--primary)]">
                  monitoring
                </span>
              </div>
              {[
                ["Forks", "Most frequent"],
                ["Pins", "Detected across games"],
                ["Hanging pieces", "Review available"],
              ].map(([name, status], index) => (
                <div key={name} className="py-4 last:pb-0">
                  <div className="flex justify-between gap-4 text-sm">
                    <span className="font-semibold">{name}</span>
                    <span className="text-[var(--on-surface-variant)]">
                      {status}
                    </span>
                  </div>
                  <div className="mt-2 h-2 overflow-hidden rounded-full bg-[var(--surface-container)]">
                    <div
                      className="h-full rounded-full bg-[var(--primary)]"
                      style={{ width: `${78 - index * 17}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--primary)]">
                Game analysis
              </p>
              <h2 className="mt-4 font-display text-4xl font-bold tracking-tight sm:text-5xl">
                Find the mistakes that keep coming back.
              </h2>
              <p className="mt-5 text-base leading-7 text-[var(--on-surface-variant)]">
                SecondMove reviews PGN files with Stockfish, identifies
                inaccuracies, mistakes, blunders, and tactical motifs, and saves
                each analysis to your game history.
              </p>
              <PrimaryButton
                onClick={() => onAuthenticate("signin")}
                className="mt-7"
              >
                Start an analysis
              </PrimaryButton>
            </div>
          </div>
        </section>

        <section
          id="profile"
          className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-20 sm:px-6 lg:grid-cols-2 lg:px-8"
        >
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--primary)]">
              Player profile
            </p>
            <h2 className="mt-4 font-display text-4xl font-bold tracking-tight sm:text-5xl">
              See how you make decisions.
            </h2>
            <p className="mt-5 text-base leading-7 text-[var(--on-surface-variant)]">
              Your profile summarizes results, error trends, tactical
              tendencies, and play-style signals from the games you have
              analyzed.
            </p>
            <PrimaryButton
              onClick={() => onAuthenticate("signin")}
              className="mt-7"
            >
              View your profile
            </PrimaryButton>
          </div>
          <div className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 shadow-lg">
            <div className="flex items-center gap-3 border-b border-[var(--outline-variant)] pb-4">
              <span className="material-symbols-outlined flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--secondary-container)] text-[var(--primary)]">
                psychology
              </span>
              <div>
                <h3 className="font-display text-lg font-bold">Play style</h3>
                <p className="text-xs text-[var(--on-surface-variant)]">
                  Based on qualifying decisions in your analyzed games
                </p>
              </div>
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {[
                ["Aggressiveness", "Attacking pressure"],
                ["Initiative seeking", "Forcing play"],
                ["Risk taking", "Accepted risk"],
                ["Tactical preference", "Concrete tactics"],
              ].map(([title, detail]) => (
                <div
                  key={title}
                  className="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-4"
                >
                  <p className="font-bold">{title}</p>
                  <p className="mt-1 text-xs text-[var(--on-surface-variant)]">
                    {detail}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section
          id="coach"
          className="border-y border-[var(--outline-variant)] bg-[var(--surface-container-low)]"
        >
          <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-20 sm:px-6 lg:grid-cols-2 lg:px-8">
            <div className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-5 shadow-lg">
              <div className="flex items-center gap-3 border-b border-[var(--outline-variant)] pb-4">
                <span className="material-symbols-outlined flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--primary)] text-[var(--on-primary)]">
                  forum
                </span>
                <div>
                  <h3 className="font-display text-lg font-bold">
                    SecondMove Coach
                  </h3>
                  <p className="text-xs text-[var(--on-surface-variant)]">
                    Uses your analyzed game data
                  </p>
                </div>
              </div>
              <div className="mt-4 space-y-3">
                <p className="ml-auto max-w-[85%] rounded-xl bg-[var(--primary)] px-4 py-3 text-sm text-[var(--on-primary)]">
                  What should I work on?
                </p>
                <div className="max-w-[90%] rounded-xl bg-[var(--surface-container)] px-4 py-3 text-sm leading-6 text-[var(--on-surface)]">
                  Based on your game history, your most significant area for
                  improvement is your performance in the middlegame.
                </div>
                <div className="rounded-xl border border-[var(--outline-variant)] px-4 py-3 text-sm text-[var(--on-surface-variant)]">
                  Ask your coach…
                </div>
              </div>
            </div>
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--primary)]">
                Chess coach
              </p>
              <h2 className="mt-4 font-display text-4xl font-bold tracking-tight sm:text-5xl">
                Ask questions about your own games.
              </h2>
              <p className="mt-5 text-base leading-7 text-[var(--on-surface-variant)]">
                The coach can discuss your stored analyses, player profile,
                tactical patterns, and play-style data in a chat.
              </p>
              <PrimaryButton
                onClick={() => onAuthenticate("signin")}
                className="mt-7"
              >
                Open the coach
              </PrimaryButton>
            </div>
          </div>
        </section>

        <section
          id="how-it-works"
          className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8"
        >
          <div className="mx-auto max-w-2xl text-center">
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-[var(--primary)]">
              How it works
            </p>
            <h2 className="mt-4 font-display text-4xl font-bold tracking-tight sm:text-5xl">
              Three steps from game to review.
            </h2>
          </div>
          <div className="mt-12 grid gap-4 md:grid-cols-3">
            {[
              [
                "upload_file",
                "1",
                "Upload a PGN",
                "Choose your color and upload a game file.",
              ],
              [
                "analytics",
                "2",
                "Review the analysis",
                "See engine feedback, move classifications, and tactical motifs.",
              ],
              [
                "insights",
                "3",
                "Track your patterns",
                "Use your history, profile, and coach to decide what to practice.",
              ],
            ].map(([icon, number, title, copy]) => (
              <article
                key={number}
                className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-6"
              >
                <div className="flex items-center justify-between">
                  <span className="material-symbols-outlined text-3xl text-[var(--primary)]">
                    {icon}
                  </span>
                  <span className="text-sm font-bold text-[var(--outline)]">
                    {number}
                  </span>
                </div>
                <h3 className="mt-7 font-display text-xl font-bold">{title}</h3>
                <p className="mt-2 text-sm leading-6 text-[var(--on-surface-variant)]">
                  {copy}
                </p>
              </article>
            ))}
          </div>
          <div className="mt-16 rounded-3xl border border-[var(--outline-variant)] bg-[var(--surface-container-low)] px-6 py-12 text-center text-[var(--on-surface)] sm:px-10">
            <h2 className="font-display text-3xl font-bold sm:text-4xl">
              Ready to review your next game?
            </h2>
            <button
              type="button"
              onClick={() => onAuthenticate("signin")}
              className="mt-7 rounded-xl bg-[var(--primary)] px-6 py-3 font-bold text-[var(--on-primary)] shadow-lg transition hover:-translate-y-0.5"
            >
              Log in to SecondMove
            </button>
          </div>
        </section>
      </main>

      <footer className="border-t border-[var(--outline-variant)]">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-8 text-sm text-[var(--on-surface-variant)] sm:flex-row sm:px-6 lg:px-8">
          <SecondMoveLogo compact />
          <p>Analyze your games. Learn from your patterns.</p>
        </div>
      </footer>
    </div>
  );
}
