import type { AnalysisResponse, ApiErrorBody, PlayerColor } from "@/types/analysis";
import type { BehaviorAnalyzeRequest, BehaviorModel } from "@/types/behavior";
import type { StoredGameDetail, StoredGamesListResponse } from "@/types/games";
import type { PlayerProfile, ProfileAnalyzeRequest } from "@/types/profile";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function formatApiError(body: ApiErrorBody, status: number): string {
  if (typeof body.detail === "string") {
    return body.detail;
  }
  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => item.msg).join(", ");
  }
  return `Request failed with status ${status}`;
}

/**
 * Upload a PGN file to the FastAPI /analyze endpoint.
 * Uses fetch + FormData so the browser sends multipart/form-data.
 */
export async function analyzePgnFile(
  file: File,
  playerColor: PlayerColor,
  userId?: string,
): Promise<AnalysisResponse> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("player_color", playerColor);
  if (userId?.trim()) {
    formData.append("user_id", userId.trim());
  }

  const response = await fetch(`${API_BASE}/analyze`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    let message = `Analysis failed (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // Response was not JSON — keep generic message.
    }
    throw new Error(message);
  }

  return (await response.json()) as AnalysisResponse;
}

export async function analyzeBehavior(userId: string): Promise<BehaviorModel> {
  const body: BehaviorAnalyzeRequest = { user_id: userId.trim() };
  const response = await fetch(`${API_BASE}/behavior/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    let message = `Behavior analysis failed (${response.status})`;
    try {
      const errorBody = (await response.json()) as ApiErrorBody;
      message = formatApiError(errorBody, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as BehaviorModel;
}

export async function generatePlayerProfile(
  userId: string,
): Promise<PlayerProfile> {
  const body: ProfileAnalyzeRequest = { user_id: userId.trim() };
  const response = await fetch(`${API_BASE}/profile/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    let message = `Profile generation failed (${response.status})`;
    try {
      const errorBody = (await response.json()) as ApiErrorBody;
      message = formatApiError(errorBody, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as PlayerProfile;
}

export async function listRecentGames(userId: string): Promise<StoredGamesListResponse> {
  const params = new URLSearchParams({ user_id: userId.trim() });
  const response = await fetch(`${API_BASE}/games?${params}`);

  if (!response.ok) {
    let message = `Failed to load games (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as StoredGamesListResponse;
}

export async function getStoredGame(
  gameId: number,
  userId: string,
): Promise<StoredGameDetail> {
  const params = new URLSearchParams({ user_id: userId.trim() });
  const response = await fetch(`${API_BASE}/games/${gameId}?${params}`);

  if (!response.ok) {
    let message = `Failed to load game (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as StoredGameDetail;
}

export function lichessImportUrl(gameId: number, userId: string): string {
  const params = new URLSearchParams({ user_id: userId.trim() });
  return `${API_BASE}/games/${gameId}/lichess?${params}`;
}

export async function deleteStoredGame(gameId: number, userId: string): Promise<void> {
  const params = new URLSearchParams({ user_id: userId.trim() });
  const response = await fetch(`${API_BASE}/games/${gameId}?${params}`, {
    method: "DELETE",
  });

  if (!response.ok && response.status !== 204) {
    let message = `Failed to delete game (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }
}
