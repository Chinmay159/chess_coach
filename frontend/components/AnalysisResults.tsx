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
    badge: "bg-amber-100 text-amber-800 ring-amber-300",
    row: "border-amber-300 bg-amber-50/70",
  },
  mistake: {
    label: "Mistake",
    badge: "bg-orange-100 text-orange-800 ring-orange-300",
    row: "border-orange-300 bg-orange-50/70",
  },
  blunder: {
    label: "Blunder",
    badge: "bg-red-100 text-red-800 ring-red-300",
    row: "border-red-300 bg-red-50/70",
  },
};

function formatCp(cp: number): string {
  const pawns = (cp / 100).toFixed(2);
  return cp >= 0 ? `+${pawns}` : pawns;
}

function moveLabel(issue: MoveIssue): string {
  const suffix = issue.color === "white" ? "" : "...";
  return `${issue.move_number}${suffix}`;
}

function highlightMoveLabel(highlight: MoveHighlight): string {
  const suffix = highlight.color === "white" ? "" : "...";
  return `${highlight.move_number}${suffix}`;
}

function HighlightCard({ highlight }: { highlight: MoveHighlight }) {
  return (
    <article className="rounded-2xl border border-sky-300 bg-sky-50/80 p-4 shadow-sm shadow-sky-900/10">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="font-mono text-sm text-stone-500">
            Move {highlightMoveLabel(highlight)}
          </span>
          <span className="rounded-full bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-800 ring-1 ring-inset ring-sky-300">
            Spectacular
          </span>
        </div>
        <span className="text-sm font-semibold text-sky-800">
          {highlight.sacrifice_cp} cp sacrifice
        </span>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-stone-500">You played</dt>
          <dd className="font-mono font-semibold text-stone-900">
            {highlight.player_move}
          </dd>
        </div>
        <div>
          <dt className="text-stone-500">Engine choice</dt>
          <dd className="font-mono font-semibold text-sky-800">
            {highlight.best_move}
          </dd>
        </div>
        <div>
          <dt className="text-stone-500">Eval before</dt>
          <dd className="font-mono text-stone-800">
            {formatCp(highlight.eval_before_cp)}
          </dd>
        </div>
        <div>
          <dt className="text-stone-500">Eval after</dt>
          <dd className="font-mono text-stone-800">
            {formatCp(highlight.eval_after_played_cp)}
          </dd>
        </div>
      </dl>

    </article>
  );
}

function IssueCard({ issue }: { issue: MoveIssue }) {
  const style = CATEGORY_STYLES[issue.category];

  return (
    <article
      className={`rounded-2xl border p-4 shadow-sm ${style.row}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="font-mono text-sm text-stone-500">
            Move {moveLabel(issue)}
          </span>
          <span
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${style.badge}`}
          >
            {style.label}
          </span>
        </div>
        <span className="text-sm font-semibold text-red-700">
          −{issue.centipawn_loss} cp
        </span>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-stone-500">You played</dt>
          <dd className="font-mono font-semibold text-stone-900">{issue.player_move}</dd>
        </div>
        <div>
          <dt className="text-stone-500">Best move</dt>
          <dd className="font-mono font-semibold text-emerald-800">{issue.best_move}</dd>
        </div>
        <div>
          <dt className="text-stone-500">Eval before</dt>
          <dd className="font-mono text-stone-800">{formatCp(issue.eval_before_cp)}</dd>
        </div>
        <div>
          <dt className="text-stone-500">Eval after</dt>
          <dd className="font-mono text-stone-800">{formatCp(issue.eval_after_played_cp)}</dd>
        </div>
      </dl>

      {issue.missed_mate && issue.note && (
        <p className="mt-4 rounded-xl border border-red-300 bg-red-100 px-4 py-3 text-sm font-medium text-red-900">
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
      <header className="rounded-2xl border border-emerald-800/15 bg-white/85 p-6 shadow-lg shadow-emerald-950/10">
        <h2 className="text-lg font-semibold text-stone-950">Game summary</h2>
        <p className="mt-1 text-sm text-stone-600">
          Your mistakes as <span className="capitalize text-stone-900">{colorLabel}</span>
        </p>
        <p className="mt-2 text-stone-700">
          <span className="font-semibold text-stone-950">{summary.white}</span> vs{" "}
          <span className="font-semibold text-stone-950">{summary.black}</span>
          {summary.result && (
            <span className="ml-2 text-stone-500">· {summary.result}</span>
          )}
        </p>
        {summary.event && (
          <p className="mt-1 text-sm text-stone-500">{summary.event}</p>
        )}
        <div className="mt-4 flex flex-wrap gap-4 text-sm">
          {highlights.length > 0 && (
            <span className="font-medium text-sky-700">
              {highlights.length} spectacular
            </span>
          )}
          <span className="font-medium text-amber-700">{counts.inaccuracy} inaccuracies</span>
          <span className="font-medium text-orange-700">{counts.mistake} mistakes</span>
          <span className="font-medium text-red-700">{counts.blunder} blunders</span>
        </div>
      </header>

      {highlights.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-sm font-bold uppercase tracking-wider text-sky-800">
            Spectacular moves
          </h3>
          <ul className="space-y-3">
            {highlights.map((highlight) => (
              <li key={`${highlight.ply}-${highlight.player_move}`}>
                <HighlightCard highlight={highlight} />
              </li>
            ))}
          </ul>
        </section>
      )}

      {issues.length === 0 ? (
        <p className="rounded-2xl border border-emerald-200 bg-emerald-50 px-6 py-8 text-center text-emerald-900 shadow-sm">
          No inaccuracies, mistakes, or blunders for {colorLabel} at the current depth.
        </p>
      ) : (
        <ul className="space-y-3">
          {issues.map((issue) => (
            <li key={`${issue.ply}-${issue.player_move}`}>
              <IssueCard issue={issue} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
