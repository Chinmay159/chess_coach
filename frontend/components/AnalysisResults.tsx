import type {
  AnalysisResponse,
  MistakeCategory,
  MoveHighlight,
  MoveIssue,
  PlayerColor,
  TacticalEvent,
} from "@/types/analysis";
import { buildAnalysisReviewItems, tacticalEventKey } from "@/lib/analysisReviewItems.mjs";

interface AnalysisResultsProps {
  data: AnalysisResponse;
  playerColor: PlayerColor;
}

const CATEGORY_STYLES: Record<
  MistakeCategory,
  { label: string; badge: string; row: string }
> = {
  inaccuracy: {
    label: "Inaccuracy",
    badge: "border border-yellow-400 bg-[var(--surface-container)] text-yellow-500 ring-1 ring-inset ring-yellow-400",
    row: "border-yellow-400 bg-[var(--surface-container-lowest)]",
  },
  mistake: {
    label: "Mistake",
    badge: "border border-orange-400 bg-[var(--surface-container)] text-orange-500 ring-1 ring-inset ring-orange-400",
    row: "border-orange-400 bg-[var(--surface-container-lowest)]",
  },
  blunder: {
    label: "Blunder",
    badge: "border border-[var(--blunder-red)] bg-[var(--surface-container)] text-[var(--blunder-red)] ring-1 ring-inset ring-[var(--blunder-red)]",
    row: "border-[var(--blunder-red)] bg-[var(--surface-container-lowest)]",
  },
};

function formatCp(cp: number, playerColor: PlayerColor): string {
  const displayCp = playerColor === "black" ? -cp : cp;
  const pawns = (displayCp / 100).toFixed(2);
  return displayCp >= 0 ? `+${pawns}` : pawns;
}

function moveLabel(issue: MoveIssue): string {
  const suffix = issue.color === "white" ? "" : "...";
  return `${issue.move_number}${suffix}`;
}

function highlightMoveLabel(highlight: MoveHighlight): string {
  const suffix = highlight.color === "white" ? "" : "...";
  return `${highlight.move_number}${suffix}`;
}

function eventMoveLabel(event: TacticalEvent): string {
  const suffix = event.color === "white" ? "" : "...";
  return `${event.move_number}${suffix}`;
}

function tacticLabel(tag: string): string {
  if (tag === "checkmate") {
    return "Checkmate";
  }
  if (tag === "pin") {
    return "Pin";
  }
  if (tag === "missed_fork") {
    return "Missed Fork";
  }
  if (tag === "missed_skewer") {
    return "Missed Skewer";
  }
  if (tag === "hanging_piece") {
    return "Hanging Piece";
  }
  if (tag === "hung_piece") {
    return "Hung Piece";
  }
  if (tag === "back_rank_tactic") {
    return "Back-Rank Mate";
  }
  if (tag === "removal_of_defender") {
    return "Removing the Defender";
  }
  if (tag === "discovered_attack") {
    return "Discovered Attack";
  }
  if (tag === "double_check") {
    return "Double Check";
  }
  if (tag === "trapped_piece") {
    return "Trapped Piece";
  }
  if (tag === "interference") {
    return "Interference";
  }
  if (tag === "overload") {
    return "Overload";
  }
  return tag
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function foundTacticsLabel(events: TacticalEvent[]): string {
  return `Found ${events.map((event) => tacticLabel(event.legacy_tag ?? event.motif)).join(" + ")}`;
}

const TACTIC_NOTE_KEYWORDS: Record<string, string[]> = {
  back_rank_tactic: ["back-rank", "back rank"],
  checkmate: ["checkmate", "mate"],
  discovered_attack: ["discovered attack"],
  double_check: ["double check"],
  fork: ["fork"],
  hanging_piece: ["hanging piece"],
  hung_piece: ["hanging", "protection"],
  missed_fork: ["fork"],
  missed_skewer: ["skewer"],
  pin: ["pin", "pinned"],
  promotion_tactic: ["promotion", "promote", "promoted"],
  removal_of_defender: ["defender"],
  sacrifice: ["sacrifice"],
  skewer: ["skewer"],
  trapped_piece: ["trapped piece", "trapped"],
  interference: ["interference", "blocked", "line of defense"],
  overload: ["overload", "defend both", "protected"],
};

function fallbackTacticNote(tag: string): string | null {
  if (tag === "checkmate") {
    return "Checkmate was the key tactic in this position. Look for forcing mate threats before choosing a quieter move.";
  }
  if (tag === "pin") {
    return "A pin was involved: one piece could not move safely because it would expose a more valuable piece behind it.";
  }
  if (tag === "fork") {
    return "You missed a fork: one move could have attacked two important enemy targets at the same time.";
  }
  if (tag === "missed_fork") {
    return "Your move allowed a fork: the opponent can attack two important targets at once.";
  }
  if (tag === "skewer") {
    return "You missed a skewer: a forcing attack could have driven a valuable piece away and won the piece behind it.";
  }
  if (tag === "missed_skewer") {
    return "Your move allowed a skewer: the opponent can attack a valuable piece and win material behind it.";
  }
  if (tag === "hanging_piece") {
    return "You missed a hanging piece: an opponent's piece had more attackers than defenders and could be won.";
  }
  if (tag === "hung_piece") {
    return "You left a piece hanging: after your move it had more attackers than defenders.";
  }
  if (tag === "back_rank_tactic") {
    return "Back-rank mate was involved: the king's escape squares were limited, making the back rank tactically vulnerable.";
  }
  if (tag === "promotion_tactic") {
    return "A promotion tactic was available or allowed. Passed pawns near promotion need to be checked before every move.";
  }
  if (tag === "sacrifice") {
    return "A sacrifice was involved: material could be given up for a tactical payoff rather than an immediate trade.";
  }
  if (tag === "removal_of_defender") {
    return "Removal of the defender was involved: a defending piece could be captured or forced away, leaving another target vulnerable.";
  }
  if (tag === "discovered_attack") {
    return "A discovered attack was involved: look for the piece that could move with tempo while opening a rook, bishop, or queen behind it. That uncovered line is usually the real threat.";
  }
  if (tag === "double_check") {
    return "A double check was involved: one piece could move with check while also opening a second line of check from a rook, bishop, or queen. The king has to respond, so this is highly forcing.";
  }
  if (tag === "trapped_piece") {
    return "A trapped piece tactic was involved: an attacked piece had no safe escape squares, so it could be won after being chased or attacked.";
  }
  if (tag === "interference") {
    return "An interference tactic was involved: a piece could block a defender's line of sight, cutting off protection from a valuable piece or square.";
  }
  if (tag === "overload") {
    return "An overload tactic was involved: one defender had too many important jobs, so a forcing move made it lose one of them.";
  }
  return null;
}

function noteMatchesTag(note: string, tag: string): boolean {
  const keywords = TACTIC_NOTE_KEYWORDS[tag] ?? [tacticLabel(tag).toLowerCase()];
  const normalizedNote = note.toLowerCase();
  return keywords.some((keyword) => normalizedNote.includes(keyword));
}

function issueNotes(
  issue: MoveIssue,
  tacticalTags: string[],
  tacticalEvents: TacticalEvent[] = [],
): string[] {
  const tags = Array.from(new Set(tacticalTags));
  const notes = issue.notes?.length ? [...issue.notes] : issue.note ? [issue.note] : [];
  const coveredTags = new Set<string>();

  tacticalEvents.forEach((event) => {
    if (event.note && !notes.includes(event.note)) {
      notes.push(event.note);
    }
  });

  notes.forEach((note) => {
    tags.forEach((tag) => {
      if (noteMatchesTag(note, tag)) {
        coveredTags.add(tag);
      }
    });
  });

  tags.forEach((tag) => {
    if (coveredTags.has(tag)) {
      return;
    }

    const fallback = fallbackTacticNote(tag);
    if (fallback && !notes.includes(fallback)) {
      notes.push(fallback);
      coveredTags.add(tag);
    }
  });

  return notes;
}

function firstReasonValue(event: TacticalEvent, prefix: string): string | null {
  const reason = event.evidence?.deterministic_reasons?.find((item) =>
    item.toLowerCase().startsWith(prefix.toLowerCase()),
  );
  if (!reason) {
    return null;
  }
  return reason.slice(prefix.length).trim();
}

function piecePhrase(piece: string | undefined, square: string | undefined): string | null {
  if (!piece && !square) {
    return null;
  }
  if (!piece) {
    return square ?? null;
  }
  const color = piece === piece.toUpperCase() ? "white" : "black";
  const pieceName =
    {
      p: "pawn",
      n: "knight",
      b: "bishop",
      r: "rook",
      q: "queen",
      k: "king",
    }[piece.toLowerCase()] ?? "piece";
  return square ? `${color} ${pieceName} on ${square}` : `${color} ${pieceName}`;
}

function eventTargets(event: TacticalEvent, start = 1): string {
  const targetPieces = event.involved_pieces.slice(start);
  const targetSquares =
    event.involved_squares.length >= event.involved_pieces.length
      ? event.involved_squares.slice(start)
      : [];
  const maxTargets = Math.max(targetPieces.length, targetSquares.length);

  return Array.from({ length: maxTargets })
    .map((_, index) => piecePhrase(targetPieces[index], targetSquares[index]) ?? targetSquares[index])
    .filter(Boolean)
    .join(" and ");
}

function consequencePhrase(event: TacticalEvent): string {
  if (event.consequence.forced_mate) {
    return "forcing mate";
  }
  if (event.consequence.wins_piece && event.consequence.creates_major_threat) {
    return "winning material with a major threat";
  }
  if (event.consequence.wins_piece) {
    return "winning material";
  }
  if (event.consequence.creates_major_threat) {
    return "creating a major threat";
  }
  if (event.consequence.material_swing_cp != null) {
    return "gaining material";
  }
  return "earning a concrete tactical advantage";
}

function motifExplanation(event: TacticalEvent): string {
  const [fromSquare, toSquare, thirdSquare] = event.involved_squares;
  const [firstPiece, secondPiece, thirdPiece] = event.involved_pieces;
  const mover = piecePhrase(firstPiece, toSquare ?? fromSquare);
  const targets = eventTargets(event);
  const result = consequencePhrase(event);

  if (event.motif === "fork" && mover && targets) {
    return `${mover} forks ${targets}, ${result}`;
  }
  if (event.motif === "sacrifice") {
    const sacrificed = piecePhrase(firstPiece, toSquare ?? fromSquare) ?? "the sacrificed piece";
    const captured = piecePhrase(secondPiece, toSquare) ?? "material";
    return `${sacrificed} is offered against ${captured}, ${result}`;
  }
  if (event.motif === "interference") {
    const blockedLine = firstReasonValue(event, "blocked line:");
    const lostDuty = firstReasonValue(event, "lost defensive responsibility:");
    const enabled = firstReasonValue(event, "expected tactical consequence:");
    if (blockedLine && lostDuty) {
      return `it blocks the ${blockedLine} line, removing ${lostDuty} and enabling ${enabled ?? result}`;
    }
    if (mover && targets) {
      return `${mover} blocks a sliding line to ${targets}, ${result}`;
    }
  }
  if (event.motif === "removal_of_defender") {
    const defender = piecePhrase(secondPiece, toSquare ?? fromSquare) ?? "the defender";
    const target = piecePhrase(thirdPiece, thirdSquare) ?? "the target";
    return `${defender} is neutralized, leaving ${target} vulnerable and ${result}`;
  }
  if (event.motif === "overload") {
    const defender = firstReasonValue(event, "overloaded defender:");
    const firstDuty = firstReasonValue(event, "first responsibility:");
    const lostDuty = firstReasonValue(event, "lost responsibility:");
    if (defender && firstDuty && lostDuty) {
      return `${defender} cannot maintain both ${firstDuty} and ${lostDuty}, so the tactic ${result}`;
    }
    const fallbackDefender = piecePhrase(secondPiece, fromSquare) ?? "one defender";
    return `${fallbackDefender} is overloaded and cannot keep every defensive duty, ${result}`;
  }
  if (event.motif === "trapped_piece") {
    const trapped = piecePhrase(secondPiece, thirdSquare ?? toSquare) ?? "the attacked piece";
    return `${trapped} has no safe escape, so the tactic ${result}`;
  }
  if (event.motif === "skewer" && mover && targets) {
    return `${mover} skewers ${targets}, ${result}`;
  }
  if (event.motif === "discovered_attack" && mover && targets) {
    return `${mover} moves with tempo and opens an attack on ${targets}, ${result}`;
  }
  if (event.motif === "double_check" && mover) {
    return `${mover} gives double check, forcing the king and ${result}`;
  }
  if (event.motif === "promotion_tactic") {
    const promotionSquare = toSquare ?? event.involved_squares.at(-1);
    return `the pawn reaches ${promotionSquare ?? "the promotion path"}, ${result}`;
  }
  if (event.note) {
    return event.note.replace(/\.$/, "");
  }
  if (mover && targets) {
    return `${mover} targets ${targets}, ${result}`;
  }
  return `the move creates a concrete ${tacticLabel(event.legacy_tag ?? event.motif).toLowerCase()} tactic`;
}

function combinedExplanation(events: TacticalEvent[]): string {
  const explanations = events.map(motifExplanation);
  const [first, ...rest] = explanations;
  if (!first) {
    return "This move creates a concrete tactical advantage.";
  }
  const sentence = [first, ...rest.map((item) => `while ${item}`)].join(" ");
  return `${sentence.charAt(0).toUpperCase()}${sentence.slice(1)}.`;
}

function HighlightCard({
  highlight,
  playerColor,
}: {
  highlight: MoveHighlight;
  playerColor: PlayerColor;
}) {
  return (
    <article className="premium-panel rounded-2xl p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="font-mono text-sm text-[var(--on-surface-variant)]">
            Move {highlightMoveLabel(highlight)}
          </span>
          <span className="rounded-full bg-[var(--secondary-container)] px-2.5 py-0.5 text-xs font-semibold text-[var(--primary)] ring-1 ring-inset ring-[var(--outline-variant)]">
            Spectacular
          </span>
        </div>
        <span className="text-sm font-semibold text-[var(--primary)]">
          {highlight.sacrifice_cp} cp sacrifice
        </span>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-[var(--on-surface-variant)]">You played</dt>
          <dd className="font-mono font-semibold text-[var(--on-surface)]">
            {highlight.player_move}
          </dd>
        </div>
        <div>
          <dt className="text-[var(--on-surface-variant)]">Engine choice</dt>
          <dd className="font-mono font-semibold text-[var(--primary)]">
            {highlight.best_move}
          </dd>
        </div>
        <div>
          <dt className="text-[var(--on-surface-variant)]">Eval before</dt>
          <dd className="font-mono text-[var(--on-surface)]">
            {formatCp(highlight.eval_before_cp, playerColor)}
          </dd>
        </div>
        <div>
          <dt className="text-[var(--on-surface-variant)]">Eval after</dt>
          <dd className="font-mono text-[var(--on-surface)]">
            {formatCp(highlight.eval_after_played_cp, playerColor)}
          </dd>
        </div>
      </dl>

    </article>
  );
}

function TacticalEventCard({
  events,
  playerColor,
}: {
  events: TacticalEvent[];
  playerColor: PlayerColor;
}) {
  const primary = events[0];
  const motifs = Array.from(
    new Set(events.flatMap((event) => [event.legacy_tag ?? event.motif, ...(event.supporting_motifs ?? [])])),
  );
  const evalAfter = events.find((event) => event.consequence.eval_after_move_cp != null)?.consequence
    .eval_after_move_cp;

  return (
    <article className="rounded-2xl border border-[var(--primary)] bg-[var(--surface-container-lowest)] p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono text-sm text-[var(--on-surface-variant)]">
            Move {eventMoveLabel(primary)}
          </span>
          <span className="rounded-full border border-[var(--primary)] bg-[var(--secondary-container)] px-2.5 py-0.5 text-xs font-semibold text-[var(--primary)] ring-1 ring-inset ring-[var(--outline-variant)]">
            {foundTacticsLabel(events)}
          </span>
          {motifs.slice(1).map((motif) => (
            <span
              key={motif}
              className="rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container)] px-2.5 py-0.5 text-xs font-semibold text-[var(--on-surface-variant)]"
            >
              {tacticLabel(motif)}
            </span>
          ))}
        </div>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-[var(--on-surface-variant)]">You played</dt>
          <dd className="font-mono font-semibold text-[var(--on-surface)]">{primary.move}</dd>
        </div>
        {evalAfter != null && (
          <div>
            <dt className="text-[var(--on-surface-variant)]">Evaluation after move</dt>
            <dd className="font-mono font-semibold text-[var(--primary)]">
              {formatCp(evalAfter, playerColor)}
            </dd>
          </div>
        )}
      </dl>

      <p className="mt-4 rounded-xl border border-[var(--primary)] bg-[var(--surface-container)] px-4 py-3 text-sm font-medium text-[var(--on-surface)]">
        {combinedExplanation(events)}
      </p>
    </article>
  );
}

function IssueCard({
  issue,
  playerColor,
  tacticalEvents = [],
}: {
  issue: MoveIssue;
  playerColor: PlayerColor;
  tacticalEvents?: TacticalEvent[];
}) {
  const style = CATEGORY_STYLES[issue.category];
  const tacticalTags = Array.from(
    new Set([
      ...(issue.tactical_tags ?? []),
      ...tacticalEvents.map((event) => event.legacy_tag ?? event.motif),
    ]),
  );
  const notes = issueNotes(issue, tacticalTags, tacticalEvents);

  return (
    <article
      className={`rounded-2xl border p-4 shadow-sm ${style.row}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <span className="font-mono text-sm text-[var(--on-surface-variant)]">
            Move {moveLabel(issue)}
          </span>
          <span
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${style.badge}`}
          >
            {style.label}
          </span>
          {tacticalTags.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {tacticalTags.map((tag) => (
                <span
                  key={tag}
                  className="rounded-full border border-[var(--primary)] bg-[var(--secondary-container)] px-2.5 py-0.5 text-xs font-semibold text-[var(--primary)]"
                >
                  {tacticLabel(tag)}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-[var(--on-surface-variant)]">You played</dt>
          <dd className="font-mono font-semibold text-[var(--on-surface)]">{issue.player_move}</dd>
        </div>
        <div>
          <dt className="text-[var(--on-surface-variant)]">Best move</dt>
          <dd className="font-mono font-semibold text-[var(--primary)]">{issue.best_move}</dd>
        </div>
        <div>
          <dt className="text-[var(--on-surface-variant)]">Eval before</dt>
          <dd className="font-mono text-[var(--on-surface)]">{formatCp(issue.eval_before_cp, playerColor)}</dd>
        </div>
        <div>
          <dt className="text-[var(--on-surface-variant)]">Eval after</dt>
          <dd className="font-mono text-[var(--on-surface)]">{formatCp(issue.eval_after_played_cp, playerColor)}</dd>
        </div>
      </dl>

      {notes.length > 0 && (
        <div className="mt-4 space-y-2">
          {notes.map((note) => (
            <p
              key={note}
              className="rounded-xl border border-[var(--blunder-red)] bg-[var(--surface-container)] px-4 py-3 text-sm font-medium text-[var(--on-surface)]"
            >
              {note}
            </p>
          ))}
        </div>
      )}
    </article>
  );
}

export default function AnalysisResults({ data, playerColor }: AnalysisResultsProps) {
  const { summary, issues } = data;
  const highlights = data.highlights ?? [];
  const tacticalEvents = data.tactical_events ?? [];
  const { foundEvents, issueEventsByPly, reviewItems } = buildAnalysisReviewItems({
    issues,
    tacticalEvents,
  });
  const colorLabel = playerColor === "white" ? "White" : "Black";
  const counts = issues.reduce(
    (acc, issue) => {
      acc[issue.category] += 1;
      return acc;
    },
    { inaccuracy: 0, mistake: 0, blunder: 0 } as Record<MistakeCategory, number>,
  );

  return (
    <section className="space-y-6">
      <header className="premium-panel rounded-2xl p-6">
        <h2 className="text-lg font-semibold text-[var(--on-surface)]">Game summary</h2>
        <p className="mt-1 text-sm text-[var(--on-surface-variant)]">
          Your mistakes as <span className="capitalize text-[var(--on-surface)]">{colorLabel}</span>
        </p>
        <p className="mt-2 text-[var(--on-surface-variant)]">
          <span className="font-semibold text-[var(--on-surface)]">{summary.white}</span> vs{" "}
          <span className="font-semibold text-[var(--on-surface)]">{summary.black}</span>
          {summary.result && (
            <span className="ml-2 text-[var(--on-surface-variant)]">· {summary.result}</span>
          )}
        </p>
        {summary.event && (
          <p className="mt-1 text-sm text-[var(--on-surface-variant)]">{summary.event}</p>
        )}
        <div className="mt-4 flex flex-wrap gap-4 text-sm">
          {highlights.length > 0 && (
            <span className="font-medium text-[var(--primary)]">
              {highlights.length} spectacular
            </span>
          )}
          {foundEvents.length > 0 && (
            <span className="font-medium text-[var(--primary)]">
              {foundEvents.length} found tactics
            </span>
          )}
          <span className="font-medium text-[var(--secondary)]">{counts.inaccuracy} inaccuracies</span>
          <span className="font-medium text-[var(--secondary)]">{counts.mistake} mistakes</span>
          <span className="font-medium text-[var(--blunder-red)]">{counts.blunder} blunders</span>
        </div>
      </header>

      {highlights.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-sm font-bold uppercase tracking-wider text-[var(--primary)]">
            Spectacular moves
          </h3>
          <ul className="space-y-3">
            {highlights.map((highlight) => (
              <li key={`${highlight.ply}-${highlight.player_move}`}>
                <HighlightCard highlight={highlight} playerColor={playerColor} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {reviewItems.length === 0 ? (
        <p className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-6 py-8 text-center text-[var(--on-surface)] shadow-sm">
          No inaccuracies, mistakes, blunders, or notable tactics for {colorLabel} at the current depth.
        </p>
      ) : (
        <ul className="space-y-3">
          {reviewItems.map((item) => (
            <li
              key={
                item.kind === "issue"
                  ? `issue-${item.issue.ply}-${item.issue.player_move}`
                  : `found-${item.ply}-${item.events.map(tacticalEventKey).join("|")}`
              }
            >
              {item.kind === "issue" ? (
                <IssueCard
                  issue={item.issue}
                  playerColor={playerColor}
                  tacticalEvents={issueEventsByPly.get(item.issue.ply)}
                />
              ) : (
                <TacticalEventCard events={item.events} playerColor={playerColor} />
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
