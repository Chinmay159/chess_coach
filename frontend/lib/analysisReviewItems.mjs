/**
 * @typedef {import("@/types/analysis").MoveIssue} MoveIssue
 * @typedef {import("@/types/analysis").TacticalEvent} TacticalEvent
 * @typedef {{ kind: "issue", ply: number, issue: MoveIssue } | { kind: "found", ply: number, events: TacticalEvent[] }} AnalysisReviewItem
 */

/**
 * @param {TacticalEvent} event
 * @returns {string}
 */
export function tacticalEventKey(event) {
  return [
    event.ply,
    event.player_interaction,
    event.motif,
    event.move,
    (event.involved_squares ?? []).join(","),
  ].join(":");
}

/**
 * @param {{ issues?: MoveIssue[], tacticalEvents?: TacticalEvent[] }} args
 * @returns {{ foundEvents: TacticalEvent[], issueEventsByPly: Map<number, TacticalEvent[]>, reviewItems: AnalysisReviewItem[] }}
 */
export function buildAnalysisReviewItems({ issues = [], tacticalEvents = [] }) {
  const issueEventKeys = new Set(
    issues.flatMap((issue) => (issue.tactical_events ?? []).map(tacticalEventKey)),
  );
  const issuePlySet = new Set(issues.map((issue) => issue.ply));
  const issueEventsByPly = new Map();

  issues.forEach((issue) => {
    issueEventsByPly.set(issue.ply, issue.tactical_events ?? []);
  });

  tacticalEvents
    .filter(
      (event) =>
        event.player_interaction !== "found" &&
        issuePlySet.has(event.ply) &&
        !issueEventKeys.has(tacticalEventKey(event)),
    )
    .forEach((event) => {
      issueEventsByPly.set(event.ply, [...(issueEventsByPly.get(event.ply) ?? []), event]);
    });

  const foundEvents = tacticalEvents.filter(
    (event) =>
      event.player_interaction === "found" &&
      event.relevance?.is_primary_idea === true &&
      !issueEventKeys.has(tacticalEventKey(event)),
  );
  const foundEventsByPly = new Map();

  foundEvents.forEach((event) => {
    foundEventsByPly.set(event.ply, [...(foundEventsByPly.get(event.ply) ?? []), event]);
  });

  /** @type {AnalysisReviewItem[]} */
  const reviewItems = [
    ...issues.map((issue) => ({ kind: "issue", ply: issue.ply, issue })),
    ...Array.from(foundEventsByPly.entries()).map(([ply, events]) => ({
      kind: "found",
      ply,
      events,
    })),
  ].sort((a, b) => a.ply - b.ply || (a.kind === "issue" ? -1 : 1));

  return { foundEvents, issueEventsByPly, reviewItems };
}
