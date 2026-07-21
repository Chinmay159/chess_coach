export type CoachRole = "user" | "assistant";

export interface CoachMessage {
  role: CoachRole;
  content: string;
}

export interface CoachChatResponse {
  message: string;
}
