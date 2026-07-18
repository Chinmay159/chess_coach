"use client";

import { useCallback, useEffect, useState } from "react";

import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import ProfileDashboard from "@/components/ProfileDashboard";
import { useAuth } from "@/components/AuthProvider";
import { generatePlayerProfile, getGamesMeta } from "@/lib/api";
import {
  clearCachedView,
  isSameMeta,
  readCachedView,
  writeCachedView,
  type ViewCacheMeta,
} from "@/lib/persistedView";
import type { PlayerProfile } from "@/types/profile";

type ViewState = "idle" | "loading" | "success" | "error";
const PROFILE_CACHE_PREFIX = "chess-coach:v2:profile";

function hasCurrentProfileShape(profile: PlayerProfile, meta?: ViewCacheMeta | null): boolean {
  const hasMistakeField =
    "most_common_mistake" in profile &&
    (profile.total_games === 0 ||
      meta?.total_games === 0 ||
      typeof profile.most_common_mistake === "string");
  const hasCurrentWeaknessMessages = !profile.weaknesses.some((weakness) =>
    weakness.startsWith("Blunder rate is high!"),
  );
  return (
    typeof profile.win_rate === "number" &&
    hasMistakeField &&
    hasCurrentWeaknessMessages
  );
}

export default function ProfilePage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [metaReady, setMetaReady] = useState(false);
  const [cacheMeta, setCacheMeta] = useState<ViewCacheMeta | null>(null);
  const [retryKey, setRetryKey] = useState(0);

  useEffect(() => {
    const userId = user?.id;
    if (!userId) {
      setMetaReady(true);
      setView("idle");
      setProfile(null);
      setCacheMeta(null);
      return;
    }

    let cancelled = false;
    const cacheKey = `${PROFILE_CACHE_PREFIX}:${userId}`;
    const cached = readCachedView<PlayerProfile>(cacheKey);
    if (cached && hasCurrentProfileShape(cached.data, cached.meta)) {
      setProfile(cached.data);
      setView("success");
      setCacheMeta(cached.meta);
    }

    async function refreshProfile(nextMeta: ViewCacheMeta) {
      setView("loading");
      setErrorMessage("");
      try {
        const data = await generatePlayerProfile();
        if (cancelled) {
          return;
        }
        setCacheMeta(nextMeta);
        setProfile(data);
        writeCachedView(cacheKey, {
          meta: nextMeta,
          data,
        });
        setView("success");
      } catch (error) {
        if (cancelled) {
          return;
        }
        setErrorMessage(
          error instanceof Error ? error.message : "Failed to generate profile.",
        );
        setView("error");
      }
    }

    getGamesMeta()
      .then((meta) => {
        if (cancelled) {
          return;
        }
        const nextMeta: ViewCacheMeta = {
          total_games: meta.total_games,
          latest_game_id: meta.latest_game_id,
          latest_game_created_at: meta.latest_game_created_at,
        };
        setCacheMeta(nextMeta);

        if (
          cached &&
          hasCurrentProfileShape(cached.data, nextMeta) &&
          isSameMeta(cached.meta, nextMeta)
        ) {
          setProfile(cached.data);
          setView("success");
        } else {
          clearCachedView(cacheKey);
          setProfile(null);
          void refreshProfile(nextMeta);
        }
      })
      .catch(() => {
        if (cancelled) {
          return;
        }
        if (cached) {
          setProfile(cached.data);
          setView("success");
          setCacheMeta(cached.meta);
        } else {
          setView("idle");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setMetaReady(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [retryKey, user?.id]);

  const handleRetry = useCallback(() => {
    setRetryKey((key) => key + 1);
    setErrorMessage("");
  }, []);

  return (
    <main className="page-shell">
      <header className="mb-8">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
          Profile
        </p>
        <h1 className="font-display mt-2 text-4xl font-bold text-[var(--primary)]">
          Your player profile
        </h1>
        <p className="mt-3 max-w-2xl text-[var(--on-surface-variant)]">
          Aggregates every stored game into rates, patterns, strengths, and
          weaknesses, giving you a foundation for personalized coaching.
        </p>
      </header>

      <div className="mt-8">
        {view === "loading" && <LoadingState />}
        {view === "error" && (
          <ErrorState message={errorMessage} onRetry={handleRetry} />
        )}
        {view === "success" && profile && (
          <ProfileDashboard profile={profile} />
        )}
        {view === "idle" && metaReady && (
          <p className="premium-panel rounded-2xl px-6 py-8 text-sm text-[var(--on-surface-variant)]">
            {cacheMeta
              ? "Your profile is up to date."
              : "Analyze games on the home page while signed in to build your profile."}
          </p>
        )}
      </div>
    </main>
  );
}
