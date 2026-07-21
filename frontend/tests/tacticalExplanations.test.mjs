import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { motifExplanation } from "../lib/tacticalExplanations.mjs";

function skewerEvent(overrides = {}) {
  return {
    motif: "skewer",
    player_interaction: "found",
    legacy_tag: "skewer",
    move: "Ra2+",
    move_number: 34,
    ply: 67,
    color: "black",
    involved_squares: ["a8", "a2", "b2", "c2"],
    involved_pieces: ["r", "K", "Q"],
    consequence: {
      material_swing_cp: 400,
      evaluation_swing_cp: 350,
      eval_after_move_cp: -320,
      forced_mate: false,
      wins_piece: true,
      creates_major_threat: false,
    },
    evidence: {
      deterministic_reasons: [],
      engine_line: [],
      validation_line: [],
    },
    relevance: {
      confidence: 0.9,
      importance: 0.8,
      coaching_relevance: 0.8,
      is_primary_idea: true,
    },
    supporting_motifs: [],
    ...overrides,
  };
}

describe("motifExplanation skewer wording", () => {
  it("uses the validated attacker, front target, and rear target order", () => {
    const explanation = motifExplanation(skewerEvent());

    assert.match(
      explanation,
      /black rook on a2 skewers white king on b2, forcing it to move and exposing white queen on c2/,
    );
  });

  it("does not dump extra unrelated aligned targets into the skewer sentence", () => {
    const explanation = motifExplanation(
      skewerEvent({
        involved_squares: ["a8", "a2", "b2", "c2", "e2"],
        involved_pieces: ["r", "K", "Q", "R"],
      }),
    );

    assert.match(explanation, /exposing white queen on c2/);
    assert.doesNotMatch(explanation, /e2/);
    assert.doesNotMatch(explanation, /white rook/);
  });

  it("falls back instead of reusing the attacker square as a target square", () => {
    const explanation = motifExplanation(
      skewerEvent({
        involved_squares: ["a8", "a2", "a2", "c2"],
        involved_pieces: ["r", "K", "Q"],
      }),
    );

    assert.equal(
      explanation,
      "the skewer forces a valuable piece to move and exposes material behind it, winning material",
    );
    assert.doesNotMatch(explanation, /rook on a2 skewers white king on a2/);
  });
});
