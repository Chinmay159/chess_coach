const STORAGE_KEY = "chess-coach-user-id";
const DEFAULT_USER_ID = "demo-user";

export function getUserId(): string {
  if (typeof window === "undefined") {
    return DEFAULT_USER_ID;
  }
  return localStorage.getItem(STORAGE_KEY) ?? DEFAULT_USER_ID;
}

export function setUserId(userId: string): void {
  if (typeof window === "undefined") {
    return;
  }
  localStorage.setItem(STORAGE_KEY, userId.trim() || DEFAULT_USER_ID);
}
