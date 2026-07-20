import type { MoveIssue, TacticalEvent } from "@/types/analysis";

export type AnalysisReviewItem =
  | { kind: "issue"; ply: number; issue: MoveIssue }
  | { kind: "found"; ply: number; events: TacticalEvent[] };

export function tacticalEventKey(event: TacticalEvent): string;

export function buildAnalysisReviewItems(args: {
  issues?: MoveIssue[];
  tacticalEvents?: TacticalEvent[];
}): {
  foundEvents: TacticalEvent[];
  issueEventsByPly: Map<number, TacticalEvent[]>;
  reviewItems: AnalysisReviewItem[];
};
