import type {
  AnalysisResponse,
  MistakeCategory,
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
    badge: "bg-amber-500/20 text-amber-200 ring-amber-500/30",
    row: "border-amber-500/20",
  },
  mistake: {
    label: "Mistake",
    badge: "bg-orange-500/20 text-orange-200 ring-orange-500/30",
    row: "border-orange-500/20",
  },
  blunder: {
    label: "Blunder",
    badge: "bg-red-500/20 text-red-200 ring-red-500/30",
    row: "border-red-500/20",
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

function IssueCard({ issue }: { issue: MoveIssue }) {
  const style = CATEGORY_STYLES[issue.category];
  const evalChange = issue.eval_after_played_cp - issue.eval_after_best_cp;

  return (
    <article
      className={`rounded-lg border bg-slate-900/50 p-4 ${style.row}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <span className="font-mono text-sm text-slate-400">
            Move {moveLabel(issue)}
          </span>
          <span
            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${style.badge}`}
          >
            {style.label}
          </span>
        </div>
        <span className="text-sm font-medium text-red-300">
          −{issue.centipawn_loss} cp
        </span>
      </div>

      <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
        <div>
          <dt className="text-slate-500">You played</dt>
          <dd className="font-mono font-medium text-slate-100">{issue.player_move}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Best move</dt>
          <dd className="font-mono font-medium text-emerald-300">{issue.best_move}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Eval before</dt>
          <dd className="font-mono text-slate-200">{formatCp(issue.eval_before_cp)}</dd>
        </div>
        <div>
          <dt className="text-slate-500">Eval change (played vs best)</dt>
          <dd className="font-mono text-slate-200">{formatCp(evalChange)}</dd>
        </div>
      </dl>
    </article>
  );
}

export default function AnalysisResults({ data, playerColor }: AnalysisResultsProps) {
  const { summary, issues } = data;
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
      <header className="rounded-xl border border-slate-700/60 bg-slate-900/40 p-6">
        <h2 className="text-lg font-semibold text-slate-100">Game summary</h2>
        <p className="mt-1 text-sm text-slate-400">
          Your mistakes as <span className="capitalize text-slate-200">{colorLabel}</span>
        </p>
        <p className="mt-2 text-slate-300">
          <span className="text-white">{summary.white}</span> vs{" "}
          <span className="text-white">{summary.black}</span>
          {summary.result && (
            <span className="ml-2 text-slate-500">· {summary.result}</span>
          )}
        </p>
        {summary.event && (
          <p className="mt-1 text-sm text-slate-500">{summary.event}</p>
        )}
        <div className="mt-4 flex flex-wrap gap-4 text-sm">
          <span className="text-amber-300">{counts.inaccuracy} inaccuracies</span>
          <span className="text-orange-300">{counts.mistake} mistakes</span>
          <span className="text-red-300">{counts.blunder} blunders</span>
        </div>
      </header>

      {issues.length === 0 ? (
        <p className="rounded-xl border border-emerald-500/30 bg-emerald-950/20 px-6 py-8 text-center text-emerald-100">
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
