"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import CoachChat from "@/components/CoachChat";
import { displayNameForUser, googleAvatarUrlForUser } from "@/lib/userProfile";

const navItems = [
  { href: "/", label: "Analyze", icon: "analytics" },
  { href: "/games", label: "My Games", icon: "sports_esports" },
  { href: "/profile", label: "Profile", icon: "person" },
  { href: "/behavior", label: "Play Style", icon: "psychology" },
];

export default function AppChrome({ children }: { children: React.ReactNode }) {
  const { user, signOut } = useAuth();
  const pathname = usePathname();
  const displayName = displayNameForUser(user);
  const email = user?.email ?? "Signed in";
  const avatarUrl = googleAvatarUrlForUser(user);
  const initial = displayName.charAt(0).toUpperCase();
  const [menuOpen, setMenuOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(false);

  useEffect(() => {
    const storedTheme = window.localStorage.getItem("secondmove:theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const shouldUseDark = storedTheme ? storedTheme === "dark" : prefersDark;

    setDarkMode(shouldUseDark);
    document.documentElement.classList.toggle("dark", shouldUseDark);
  }, []);

  function handleThemeToggle() {
    const nextDarkMode = !darkMode;
    setDarkMode(nextDarkMode);
    document.documentElement.classList.toggle("dark", nextDarkMode);
    window.localStorage.setItem("secondmove:theme", nextDarkMode ? "dark" : "light");
  }

  function isActive(href: string) {
    if (href === "/") {
      return pathname === "/";
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <div className="min-h-screen bg-[var(--surface)] text-[var(--on-surface)]">
      {user && (
        <aside className="fixed left-0 top-0 z-40 hidden h-screen w-64 flex-col gap-2 border-r border-[var(--outline-variant)] bg-[var(--surface-container-low)] p-4 md:flex">
          <Link href="/" className="mb-4 flex items-center gap-3 px-3 py-6">
            <span className="material-symbols-outlined flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--primary)] text-[var(--on-primary)]">
              chess
            </span>
            <span>
              <span className="block font-display text-2xl font-bold text-[var(--primary)]">
                SecondMove
              </span>
            </span>
          </Link>

          <Link
            href="/"
            className="mb-5 flex items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-3 text-sm font-bold text-[var(--on-primary)] shadow-lg shadow-emerald-950/15 transition hover:bg-[var(--primary-container)]"
          >
            <span className="material-symbols-outlined text-xl">add</span>
            New Analysis
          </Link>

          <nav className="flex flex-1 flex-col gap-1">
            {navItems.map((item) => {
              const active = isActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-4 rounded-lg px-4 py-3 text-sm font-semibold transition ${
                    active
                      ? "bg-[var(--secondary-container)] text-[var(--primary)] shadow-sm"
                      : "text-[var(--on-surface-variant)] hover:bg-[var(--surface-container-high)] hover:text-[var(--primary)]"
                  }`}
                >
                  <span
                    className="material-symbols-outlined text-[22px]"
                    style={active ? { fontVariationSettings: "'FILL' 1" } : undefined}
                  >
                    {item.icon}
                  </span>
                  {item.label}
                </Link>
              );
            })}
          </nav>

          <div className="mt-auto border-t border-[var(--outline-variant)] pt-4">
            <button
              type="button"
              onClick={() => void signOut()}
              className="flex w-full items-center gap-4 rounded-lg px-4 py-3 text-sm font-semibold text-[var(--on-surface-variant)] transition hover:bg-red-50 hover:text-red-700"
            >
              <span className="material-symbols-outlined text-[22px]">logout</span>
              Sign out
            </button>
          </div>
        </aside>
      )}

      <div className={user ? "md:ml-64" : ""}>
        {user && (
          <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[var(--outline-variant)] bg-[var(--surface)]/95 px-4 shadow-[0_4px_20px_rgba(45,90,39,0.05)] backdrop-blur sm:px-6 lg:px-12">
            <Link href="/" className="flex items-center gap-2 md:hidden">
              <span className="material-symbols-outlined text-[var(--primary)]">chess</span>
              <span className="font-display text-xl font-bold text-[var(--primary)]">
                SecondMove
              </span>
            </Link>

            <div className="hidden w-72 items-center gap-2 rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container)] px-4 py-2 md:flex">
              <span className="material-symbols-outlined text-xl text-[var(--on-surface-variant)]">
                search
              </span>
              <input
                type="search"
                placeholder="Search games..."
                className="w-full border-0 bg-transparent p-0 text-sm text-[var(--on-surface)] placeholder:text-[var(--on-surface-variant)] focus:ring-0"
              />
            </div>

            <div className="flex items-center gap-2">
              <nav className="fixed inset-x-0 bottom-0 z-50 grid grid-cols-4 border-t border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-2 py-2 shadow-[0_-8px_24px_rgba(45,90,39,0.08)] md:hidden">
                {navItems.map((item) => {
                  const active = isActive(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`flex flex-col items-center gap-1 rounded-lg px-2 py-2 text-[11px] font-semibold ${
                        active
                          ? "bg-[var(--secondary-container)] text-[var(--primary)]"
                          : "text-[var(--on-surface-variant)]"
                      }`}
                    >
                      <span className="material-symbols-outlined text-xl">{item.icon}</span>
                      {item.label}
                    </Link>
                  );
                })}
              </nav>

              <button
                type="button"
                onClick={handleThemeToggle}
                className="rounded-full p-2 text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)]"
                aria-label={darkMode ? "Use light mode" : "Use dark mode"}
                title={darkMode ? "Use light mode" : "Use dark mode"}
              >
                <span className="material-symbols-outlined">
                  {darkMode ? "light_mode" : "dark_mode"}
                </span>
              </button>

              <button
                type="button"
                className="hidden rounded-full p-2 text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)] sm:block"
                aria-label="Notifications"
              >
                <span className="material-symbols-outlined">notifications</span>
              </button>

              <div className="relative">
                <button
                  type="button"
                  onClick={() => setMenuOpen((open) => !open)}
                  className="flex max-w-[13rem] items-center gap-2 rounded-full p-1 pr-3 transition hover:bg-[var(--surface-container)]"
                  aria-expanded={menuOpen}
                  aria-haspopup="menu"
                >
                  {avatarUrl ? (
                    <img
                      src={avatarUrl}
                      alt=""
                      className="h-9 w-9 shrink-0 rounded-full border border-[var(--outline-variant)] object-cover"
                    />
                  ) : (
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[var(--outline-variant)] bg-[var(--secondary-container)] text-sm font-bold text-[var(--primary)]">
                      {initial}
                    </span>
                  )}
                  <span className="hidden truncate text-sm font-semibold text-[var(--on-surface)] sm:block">
                    {email}
                  </span>
                  <span className="material-symbols-outlined text-lg">expand_more</span>
                </button>

                {menuOpen && (
                  <div
                    role="menu"
                    className="absolute right-0 z-50 mt-2 w-56 rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-1 shadow-xl shadow-emerald-950/15"
                  >
                    <Link
                      href="/profile"
                      role="menuitem"
                      onClick={() => setMenuOpen(false)}
                      className="block rounded-lg px-3 py-2 text-sm font-semibold text-[var(--on-surface)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)]"
                    >
                      Player profile
                    </Link>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setMenuOpen(false);
                        void signOut();
                      }}
                      className="block w-full rounded-lg px-3 py-2 text-left text-sm font-semibold text-[var(--on-surface)] transition hover:bg-[var(--surface-container)] hover:text-[var(--blunder-red)]"
                    >
                      Sign out
                    </button>
                  </div>
                )}
              </div>
            </div>
          </header>
        )}

        {children}
      </div>
      {user && <CoachChat />}
    </div>
  );
}
