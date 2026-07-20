import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { buildAnalysisReviewItems, tacticalEventKey } from "../lib/analysisReviewItems.mjs";

function tacticalEvent(overrides = {}) {
  return {
    motif: "fork",
    player_interaction: "found",
    legacy_tag: "fork",
    move: "Nf7",
    move_number: 12,
    ply: 23,
    color: "white",
    involved_squares: ["f7", "h8"],
    relevance: { is_primary_idea: true },
    ...overrides,
  };
}

function issue(overrides = {}) {
  return {
    category: "blunder",
    ply: 31,
    player_move: "Qh5",
    tactical_events: [],
    ...overrides,
  };
}

describe("buildAnalysisReviewItems", () => {
  it("shows a good move with a top-level found tactical event", () => {
    const found = tacticalEvent({ motif: "interference", legacy_tag: "interference" });
    const { foundEvents, reviewItems } = buildAnalysisReviewItems({
      issues: [],
      tacticalEvents: [found],
    });

    assert.deepEqual(foundEvents, [found]);
    assert.equal(reviewItems.length, 1);
    assert.equal(reviewItems[0].kind, "found");
    assert.deepEqual(reviewItems[0].events, [found]);
  });

  it("groups multiple found motifs on the same ply into one review card", () => {
    const fork = tacticalEvent({ motif: "fork", legacy_tag: "fork", ply: 23 });
    const sacrifice = tacticalEvent({
      motif: "sacrifice",
      legacy_tag: "sacrifice",
      ply: 23,
      involved_squares: ["g5", "f7"],
    });
    const { reviewItems } = buildAnalysisReviewItems({
      issues: [],
      tacticalEvents: [fork, sacrifice],
    });

    assert.equal(reviewItems.length, 1);
    assert.equal(reviewItems[0].kind, "found");
    assert.deepEqual(reviewItems[0].events, [fork, sacrifice]);
  });

  it("does not annotate a normal good move without a tactical event", () => {
    const { foundEvents, reviewItems } = buildAnalysisReviewItems({
      issues: [],
      tacticalEvents: [],
    });

    assert.equal(foundEvents.length, 0);
    assert.equal(reviewItems.length, 0);
  });

  it("keeps existing mistake and blunder issues in the review list", () => {
    const mistake = issue({ category: "mistake", ply: 18 });
    const blunder = issue({ category: "blunder", ply: 22 });
    const { reviewItems } = buildAnalysisReviewItems({
      issues: [blunder, mistake],
      tacticalEvents: [],
    });

    assert.deepEqual(
      reviewItems.map((item) => [item.kind, item.ply]),
      [
        ["issue", 18],
        ["issue", 22],
      ],
    );
  });

  it("does not duplicate events already nested inside a move issue", () => {
    const allowed = tacticalEvent({
      motif: "overload",
      player_interaction: "allowed",
      move: "Qxd4",
      ply: 31,
      involved_squares: ["d4"],
    });
    const moveIssue = issue({ ply: 31, tactical_events: [allowed] });
    const { issueEventsByPly, reviewItems } = buildAnalysisReviewItems({
      issues: [moveIssue],
      tacticalEvents: [allowed],
    });

    assert.equal(reviewItems.length, 1);
    assert.equal(reviewItems[0].kind, "issue");
    assert.deepEqual(issueEventsByPly.get(31).map(tacticalEventKey), [tacticalEventKey(allowed)]);
  });
});
