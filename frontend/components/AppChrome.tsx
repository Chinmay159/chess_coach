"use client";

import Link from "next/link";
import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";

export default function AppChrome({ children }: { children: React.ReactNode }) {
  const { user, signOut } = useAuth();
  const email = user?.email ?? "Signed in";
  const initial = email.charAt(0).toUpperCase();
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen">
      {user && (
        <div className="mx-auto flex max-w-4xl justify-end px-4 pt-4 sm:px-6">
          <div className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((open) => !open)}
              className="flex h-11 max-w-[16rem] items-center gap-3 rounded-full border border-emerald-800/15 bg-white/80 px-3 text-left shadow-sm shadow-emerald-950/10 ring-1 ring-white/60 backdrop-blur transition hover:border-emerald-700/30 hover:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-600/30"
              aria-expanded={menuOpen}
              aria-haspopup="menu"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-700 text-sm font-bold text-white">
                {initial}
              </span>
              <span className="min-w-0">
                <span className="block text-xs font-medium uppercase tracking-wider text-stone-500">
                  Account
                </span>
                <span className="block truncate text-sm font-medium text-stone-900">
                  {email}
                </span>
              </span>
            </button>

            {menuOpen && (
              <div
                role="menu"
                className="absolute right-0 z-20 mt-2 w-56 overflow-hidden rounded-xl border border-emerald-800/15 bg-white/95 p-1 shadow-xl shadow-emerald-950/15 ring-1 ring-white/80"
              >
                <Link
                  href="/profile"
                  role="menuitem"
                  onClick={() => setMenuOpen(false)}
                  className="block rounded-lg px-3 py-2 text-sm font-medium text-stone-700 transition hover:bg-emerald-50 hover:text-emerald-800"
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
                  className="block w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-stone-700 transition hover:bg-red-50 hover:text-red-700"
                >
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      )}
      {children}
    </div>
  );
}
