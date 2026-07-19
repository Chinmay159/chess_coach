import type {
  AnalysisResponse,
  MistakeCategory,
  MoveHighlight,
  MoveIssue,
  PlayerColor,
} from "@/types/analysis";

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
    return "Removal of the Defender";
  }
  if (tag === "discovered_attack") {
    return "Discovered Attack";
  }
  if (tag === "double_check") {
    return "Double Check";
  }
  return tag
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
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

function IssueCard({ issue, playerColor }: { issue: MoveIssue; playerColor: PlayerColor }) {
  const style = CATEGORY_STYLES[issue.category];
  const tacticalTags = issue.tactical_tags ?? [];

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

      {issue.note && (
        <p className="mt-4 rounded-xl border border-[var(--blunder-red)] bg-[var(--surface-container)] px-4 py-3 text-sm font-medium text-[var(--on-surface)]">
          {issue.note}
        </p>
      )}
    </article>
  );
}

export default function AnalysisResults({ data, playerColor }: AnalysisResultsProps) {
  const { summary, issues } = data;
  const highlights = data.highlights ?? [];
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

      {issues.length === 0 ? (
        <p className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-6 py-8 text-center text-[var(--on-surface)] shadow-sm">
          No inaccuracies, mistakes, or blunders for {colorLabel} at the current depth.
        </p>
      ) : (
        <ul className="space-y-3">
          {issues.map((issue) => (
            <li key={`${issue.ply}-${issue.player_move}`}>
              <IssueCard issue={issue} playerColor={playerColor} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
