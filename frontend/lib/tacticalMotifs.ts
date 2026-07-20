import type { BehaviorModel } from "@/types/behavior";

export const MOTIF_LABELS: Record<keyof BehaviorModel["tactical_motif_rates"], string> = {
  checkmate: "Checkmate",
  fork: "Fork",
  pin: "Pin",
  skewer: "Skewer",
  hanging_piece: "Hanging Piece",
  back_rank_tactic: "Back-Rank Tactic",
  promotion_tactic: "Promotion Tactic",
  discovered_attack: "Discovered Attack",
};

export const MOTIF_ORDER = Object.keys(MOTIF_LABELS) as Array<
  keyof BehaviorModel["tactical_motif_rates"]
>;

export type TacticalMotifKey = keyof typeof MOTIF_LABELS;

export const ADVANCED_MOTIF_LABELS: Record<
  keyof NonNullable<BehaviorModel["advanced_tactical_motif_rates"]>,
  string
> = {
  removal_of_defender: "Removing the Defender",
  interference: "Interference",
  overload: "Overload",
  sacrifice: "Sacrifice",
  double_check: "Double Check",
  trapped_piece: "Trapped Piece",
};

export const ADVANCED_MOTIF_ORDER = Object.keys(ADVANCED_MOTIF_LABELS) as Array<
  keyof NonNullable<BehaviorModel["advanced_tactical_motif_rates"]>
>;

export type AdvancedTacticalMotifKey = keyof typeof ADVANCED_MOTIF_LABELS;

export function isTacticalMotifKey(value: string): value is TacticalMotifKey {
  return value in MOTIF_LABELS;
}

export function isAdvancedTacticalMotifKey(value: string): value is AdvancedTacticalMotifKey {
  return value in ADVANCED_MOTIF_LABELS;
}
