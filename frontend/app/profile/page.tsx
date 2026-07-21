"use client";

import { useCallback, useEffect, useState } from "react";

import ErrorState from "@/components/ErrorState";
import LoadingState from "@/components/LoadingState";
import ProfileDashboard from "@/components/ProfileDashboard";
import { useAuth } from "@/components/AuthProvider";
import { generatePlayerProfile, getGamesMeta } from "@/lib/api";
import { supabase } from "@/lib/supabase";
import {
  displayNameForUser,
  googleAvatarUrlForUser,
} from "@/lib/userProfile";
import {
  clearCachedView,
  isSameMeta,
  readCachedView,
  writeCachedView,
  type ViewCacheMeta,
} from "@/lib/persistedView";
import type { PlayerProfile } from "@/types/profile";

type ViewState = "idle" | "loading" | "success" | "error";
const PROFILE_CACHE_PREFIX = "chess-coach:v3:profile";

function hasCurrentProfileShape(profile: PlayerProfile, meta?: ViewCacheMeta | null): boolean {
  const hasMistakeField =
    "most_common_mistake" in profile &&
    (profile.total_games === 0 ||
      meta?.total_games === 0 ||
      typeof profile.most_common_mistake === "string");
  const hasStructuredInsights =
    Array.isArray(profile.strength_insights) &&
    Array.isArray(profile.weakness_insights) &&
    Array.isArray(profile.emerging_insights);
  return (
    typeof profile.win_rate === "number" &&
    hasMistakeField &&
    hasStructuredInsights
  );
}

function formatMemberSince(createdAt?: string): string {
  if (!createdAt) {
    return "Member since today";
  }

  try {
    return `Member since ${new Date(createdAt).toLocaleDateString(undefined, {
      month: "long",
      year: "numeric",
    })}`;
  } catch {
    return "Member since today";
  }
}

export default function ProfilePage() {
  const { user } = useAuth();
  const [view, setView] = useState<ViewState>("idle");
  const [profile, setProfile] = useState<PlayerProfile | null>(null);
  const [errorMessage, setErrorMessage] = useState("");
  const [metaReady, setMetaReady] = useState(false);
  const [cacheMeta, setCacheMeta] = useState<ViewCacheMeta | null>(null);
  const [retryKey, setRetryKey] = useState(0);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editName, setEditName] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileEditError, setProfileEditError] = useState("");
  const [imageFailed, setImageFailed] = useState(false);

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
  const displayName = displayNameForUser(user);
  const avatarUrl = googleAvatarUrlForUser(user);
  const memberSince = formatMemberSince(user?.created_at);
  const profileInitial = displayName.charAt(0).toUpperCase();

  useEffect(() => {
    setImageFailed(false);
  }, [avatarUrl]);

  function openProfileEditor() {
    setEditName(displayName);
    setProfileEditError("");
    setEditorOpen(true);
  }

  async function handleSaveProfile(event: React.FormEvent) {
    event.preventDefault();
    if (!supabase) {
      setProfileEditError("Supabase is not configured.");
      return;
    }

    const nextName = editName.trim();
    if (!nextName) {
      setProfileEditError("Name cannot be empty.");
      return;
    }

    setSavingProfile(true);
    setProfileEditError("");
    try {
      const { error } = await supabase.auth.updateUser({
        data: {
          full_name: nextName,
          name: nextName,
        },
      });

      if (error) {
        throw error;
      }
    } catch (error) {
      setProfileEditError(
        error instanceof Error ? error.message : "Could not update profile.",
      );
      setSavingProfile(false);
      return;
    }

    setImageFailed(false);
    setSavingProfile(false);
    setEditorOpen(false);
  }

  return (
    <main className="page-shell">
      <section className="mb-10 flex flex-col items-center gap-6 md:flex-row md:items-end">
        <div className="relative">
          <div className="h-32 w-32 overflow-hidden rounded-3xl shadow-xl ring-4 ring-[var(--surface-container-lowest)] md:h-40 md:w-40">
            {avatarUrl && !imageFailed ? (
              <img
                src={avatarUrl}
                alt=""
                className="h-full w-full object-cover"
                onError={() => setImageFailed(true)}
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center bg-[var(--secondary-container)] text-5xl font-bold text-[var(--primary)]">
                {profileInitial}
              </div>
            )}
          </div>
          <div className="absolute -bottom-2 -right-2 rounded-xl border-2 border-[var(--surface-container-lowest)] bg-[var(--win-sage)] p-2 text-[var(--primary)] shadow-lg">
            <span
              className="material-symbols-outlined"
              style={{ fontVariationSettings: "'FILL' 1" }}
            >
              verified
            </span>
          </div>
        </div>

        <div className="flex-1 text-center md:text-left">
          <h1 className="font-display text-3xl font-bold text-[var(--on-surface)] md:text-4xl">
            {displayName}
          </h1>
          <p className="mt-3 flex items-center justify-center gap-2 text-[var(--on-surface-variant)] md:justify-start">
            <span className="material-symbols-outlined text-[18px]">calendar_today</span>
            <span>{memberSince}</span>
          </p>
        </div>

        <button
          type="button"
          onClick={openProfileEditor}
          className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-6 py-3 text-sm font-bold text-[var(--on-primary)] shadow-md shadow-emerald-900/15 transition hover:bg-[var(--primary-container)]"
        >
          <span className="material-symbols-outlined text-[20px]">edit</span>
          Edit Profile
        </button>
      </section>

      {editorOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 px-4 backdrop-blur-[2px]">
          <form
            onSubmit={handleSaveProfile}
            className="premium-panel w-full max-w-lg rounded-2xl p-6 shadow-2xl"
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="text-sm font-semibold uppercase tracking-wider text-[var(--primary)]">
                  Edit profile
                </p>
                <h2 className="mt-2 text-2xl font-bold text-[var(--on-surface)]">
                  Update your profile
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setEditorOpen(false)}
                className="rounded-full p-2 text-[var(--on-surface-variant)] transition hover:bg-[var(--surface-container)] hover:text-[var(--primary)]"
                aria-label="Close profile editor"
              >
                <span className="material-symbols-outlined">close</span>
              </button>
            </div>

            <label
              htmlFor="profile-name"
              className="mt-6 block text-sm font-semibold text-[var(--on-surface)]"
            >
              Display name
            </label>
            <input
              id="profile-name"
              value={editName}
              onChange={(event) => setEditName(event.target.value)}
              className="mt-2 w-full rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-2 text-sm text-[var(--on-surface)] outline-none transition focus:border-[var(--primary)] focus:ring-2 focus:ring-[var(--secondary-container)]"
            />

            {profileEditError && (
              <p className="mt-4 rounded-lg border border-[var(--blunder-red)] bg-[var(--surface-container)] px-3 py-2 text-sm text-[var(--blunder-red)]">
                {profileEditError}
              </p>
            )}

            <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-end">
              <button
                type="button"
                onClick={() => setEditorOpen(false)}
                className="inline-flex min-h-11 items-center justify-center rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-5 py-2.5 text-sm font-bold text-[var(--on-surface)] transition hover:border-[var(--primary)] hover:text-[var(--primary)]"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={savingProfile}
                className="inline-flex min-h-11 items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-5 py-2.5 text-sm font-bold text-[var(--on-primary)] transition hover:bg-[var(--primary-container)] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span className="material-symbols-outlined text-[20px]">save</span>
                {savingProfile ? "Saving..." : "Save profile"}
              </button>
            </div>
          </form>
        </div>
      )}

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
