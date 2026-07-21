import type { AnalysisResponse, ApiErrorBody, PlayerColor } from "@/types/analysis";
import type { BehaviorModel } from "@/types/behavior";
import type { CoachChatResponse, CoachMessage } from "@/types/coach";
import type {
  StoredGameDetail,
  StoredGamesAllResponse,
  StoredGamesListResponse,
  StoredGamesMetaResponse,
  StoredGamesMotifResponse,
} from "@/types/games";
import type { PlayerProfile } from "@/types/profile";
import { readTextStream } from "@/lib/coachStreamReader.mjs";
import { supabase } from "@/lib/supabase";

function resolveApiBase(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
  const urls = configured
    .split(",")
    .map((url) => url.trim().replace(/\/+$/, ""))
    .filter(Boolean);

  if (typeof window !== "undefined") {
    const isLocalHost = ["localhost", "127.0.0.1"].includes(window.location.hostname);
    if (isLocalHost) {
      return (
        urls.find((url) => url.includes("127.0.0.1") || url.includes("localhost")) ??
        "http://127.0.0.1:8000"
      );
    }
  }

  return urls.find((url) => !url.includes("127.0.0.1") && !url.includes("localhost")) ?? urls[0];
}

const API_BASE = resolveApiBase();
const LICHESS_GAME_UNAVAILABLE_MESSAGE =
  "This game could not be opened on Lichess. Please check that the game link is valid and publicly accessible.";

function formatApiError(body: ApiErrorBody, status: number): string {
  if (typeof body.detail === "string") {
    return body.detail;
  }
  if (Array.isArray(body.detail)) {
    return body.detail.map((item) => item.msg).join(", ");
  }
  return `Request failed with status ${status}`;
}

async function authHeaders(): Promise<HeadersInit> {
  if (!supabase) {
    throw new Error("Supabase is not configured.");
  }
  const { data, error } = await supabase.auth.refreshSession();
  if (error) {
    throw new Error("Please sign in again.");
  }

  const token = data.session?.access_token;
  if (!token) {
    throw new Error("Please sign in again.");
  }
  return { Authorization: `Bearer ${token}` };
}

/**
 * Upload a PGN file to the FastAPI /analyze endpoint.
 * Uses fetch + FormData so the browser sends multipart/form-data.
 */
export async function analyzePgnFile(
  file: File,
  playerColor: PlayerColor,
): Promise<AnalysisResponse> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("player_color", playerColor);

  const response = await fetch(`${API_BASE}/analyze`, {
    method: "POST",
    headers: await authHeaders(),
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

export async function analyzeBehavior(): Promise<BehaviorModel> {
  const response = await fetch(`${API_BASE}/behavior/analyze`, {
    method: "POST",
    headers: await authHeaders(),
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

export async function generatePlayerProfile(): Promise<PlayerProfile> {
  const response = await fetch(`${API_BASE}/profile/analyze`, {
    method: "POST",
    headers: await authHeaders(),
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

export async function listRecentGames(): Promise<StoredGamesListResponse> {
  const response = await fetch(`${API_BASE}/games`, {
    headers: await authHeaders(),
  });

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

export async function listAllGames(): Promise<StoredGamesAllResponse> {
  const response = await fetch(`${API_BASE}/games/all`, {
    headers: await authHeaders(),
  });

  if (!response.ok) {
    let message = `Failed to load all games (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as StoredGamesAllResponse;
}

export async function listGamesByMotif(motif: string): Promise<StoredGamesMotifResponse> {
  const response = await fetch(`${API_BASE}/games/motifs/${encodeURIComponent(motif)}`, {
    headers: await authHeaders(),
  });

  if (!response.ok) {
    let message = `Failed to load motif games (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as StoredGamesMotifResponse;
}

export async function getGamesMeta(): Promise<StoredGamesMetaResponse> {
  const response = await fetch(`${API_BASE}/games/meta`, {
    headers: await authHeaders(),
  });

  if (!response.ok) {
    let message = `Failed to load game metadata (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(message);
  }

  return (await response.json()) as StoredGamesMetaResponse;
}

export async function getStoredGame(gameId: string): Promise<StoredGameDetail> {
  const response = await fetch(`${API_BASE}/games/${gameId}`, {
    headers: await authHeaders(),
  });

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

export async function importStoredGameToLichess(gameId: string): Promise<string> {
  const response = await fetch(`${API_BASE}/games/${gameId}/lichess`, {
    method: "POST",
    headers: await authHeaders(),
  });

  if (!response.ok) {
    let message = `Failed to import game (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      message = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    if (
      response.status === 400 ||
      response.status === 404 ||
      response.status === 410 ||
      response.status === 422 ||
      /Lichess import failed with status (400|404|410|422)/i.test(message)
    ) {
      message = LICHESS_GAME_UNAVAILABLE_MESSAGE;
    }
    throw new Error(message);
  }

  const body = (await response.json()) as { url: string };
  return body.url;
}

export async function deleteStoredGame(gameId: string): Promise<void> {
  const response = await fetch(`${API_BASE}/games/${gameId}`, {
    method: "DELETE",
    headers: await authHeaders(),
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

export async function sendCoachMessage(
  message: string,
  history: CoachMessage[],
): Promise<CoachChatResponse> {
  const response = await fetch(`${API_BASE}/coach/chat`, {
    method: "POST",
    headers: {
      ...(await authHeaders()),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message, history: history.slice(-10) }),
  });

  if (!response.ok) {
    let errorMessage = `The AI Coach could not respond (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      errorMessage = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(errorMessage);
  }

  return (await response.json()) as CoachChatResponse;
}

export async function streamCoachMessage(
  message: string,
  history: CoachMessage[],
  onChunk: (chunk: string) => void,
): Promise<void> {
  const response = await fetch(`${API_BASE}/coach/chat/stream`, {
    method: "POST",
    headers: {
      ...(await authHeaders()),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ message, history: history.slice(-10) }),
  });

  if (!response.ok) {
    let errorMessage = `The AI Coach could not respond (${response.status})`;
    try {
      const body = (await response.json()) as ApiErrorBody;
      errorMessage = formatApiError(body, response.status);
    } catch {
      // keep generic message
    }
    throw new Error(errorMessage);
  }

  await readTextStream(response, onChunk);
}
