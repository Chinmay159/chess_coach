export interface ViewCacheMeta {
  total_games: number;
  latest_game_id: number | null;
  latest_game_created_at: string | null;
}

export interface ViewCachePayload<T> {
  meta: ViewCacheMeta;
  data: T;
}

export function readCachedView<T>(key: string): ViewCachePayload<T> | null {
  if (typeof window === "undefined") {
    return null;
  }

  const raw = window.localStorage.getItem(key);
  if (!raw) {
    return null;
  }

  try {
    return JSON.parse(raw) as ViewCachePayload<T>;
  } catch {
    return null;
  }
}

export function writeCachedView<T>(key: string, payload: ViewCachePayload<T>): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(key, JSON.stringify(payload));
}

export function clearCachedView(key: string): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(key);
}

export function isSameMeta(a: ViewCacheMeta | null, b: ViewCacheMeta | null): boolean {
  if (!a || !b) {
    return false;
  }
  return (
    a.total_games === b.total_games &&
    a.latest_game_id === b.latest_game_id &&
    a.latest_game_created_at === b.latest_game_created_at
  );
}
