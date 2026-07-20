import Link from "next/link";

import type { BehaviorModel, PlayerInsight } from "@/types/behavior";
import {
  ADVANCED_MOTIF_LABELS,
  ADVANCED_MOTIF_ORDER,
  MOTIF_LABELS,
  MOTIF_ORDER,
} from "@/lib/tacticalMotifs";

interface BehaviorDashboardProps {
  model: BehaviorModel;
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-b border-[var(--outline-variant)] py-2 last:border-0">
      <span className="text-sm text-[var(--on-surface-variant)]">{label}</span>
      <span className="font-mono text-sm font-semibold text-[var(--on-surface)]">{value}</span>
    </div>
  );
}

function SectionCard({
  title,
  accentClass,
  className = "",
  children,
}: {
  title: string;
  accentClass: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section className={`premium-panel rounded-2xl p-6 ${className}`}>
      <h2 className={`text-lg font-semibold ${accentClass}`}>{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function formatRate(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

function formatPhase(phase: string): string {
  return phase.charAt(0).toUpperCase() + phase.slice(1);
}

function formatRisk(style: string): string {
  return style.charAt(0).toUpperCase() + style.slice(1);
}

function formatRateLabel(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

function formatTrend(trend: string): string {
  return trend
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function InsightCard({ insight, tone }: { insight: PlayerInsight; tone: "strength" | "weakness" }) {
  const borderClass =
    tone === "strength" ? "border-[var(--win-sage)]" : "border-[var(--blunder-red)]";
  const accentClass =
    tone === "strength" ? "text-[var(--primary)]" : "text-[var(--blunder-red)]";

  return (
    <article className={`rounded-xl border ${borderClass} bg-[var(--surface-container-lowest)] px-4 py-3`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className={`text-sm font-bold ${accentClass}`}>{insight.title}</h3>
        {insight.trend !== "insufficient_data" && (
          <span className="rounded-full border border-[var(--outline-variant)] bg-[var(--surface-container)] px-2 py-0.5 text-[11px] font-semibold text-[var(--on-surface-variant)]">
            {formatTrend(insight.trend)}
          </span>
        )}
      </div>
      <p className="mt-2 text-sm font-semibold text-[var(--on-surface)]">{insight.pattern}</p>
      <p className="mt-2 text-sm text-[var(--on-surface-variant)]">
        <span className="font-semibold text-[var(--on-surface)]">Evidence: </span>
        {insight.evidence}
      </p>
      <p className="mt-2 text-sm text-[var(--on-surface-variant)]">
        <span className="font-semibold text-[var(--on-surface)]">Interpretation: </span>
        {insight.interpretation}
      </p>
      <p className="mt-2 text-sm text-[var(--on-surface)]">
        <span className="font-semibold">Work on: </span>
        {insight.recommendation}
      </p>
      {insight.evidence_details.sample_warning && (
        <p className="mt-2 text-xs text-[var(--on-surface-variant)]">
          {insight.evidence_details.sample_warning}
        </p>
      )}
    </article>
  );
}

function forcingMoveLabel(rate: number): string {
  if (rate < 0.06) {
    return "Low";
  }
  if (rate <= 0.18) {
    return "Moderate";
  }
  return "High";
}

function aggressionSummary(score: number): string {
  if (score < 35) {
    return "You lean heavily towards solid play.";
  }
  if (score < 50) {
    return "You lean slightly towards solid play.";
  }
  if (score <= 60) {
    return "Your play is balanced between solid and aggressive choices.";
  }
  if (score <= 75) {
    return "You lean slightly towards aggressive play.";
  }
  return "You lean heavily towards aggressive play.";
}

function TacticalTendenciesCard({
  aggressivenessScore,
  forcingMoveRate,
  riskTakingStyle,
}: {
  aggressivenessScore: number;
  forcingMoveRate: number;
  riskTakingStyle: string;
}) {
  const clampedScore = Math.max(0, Math.min(100, aggressivenessScore));

  return (
    <section className="premium-panel flex h-full flex-col rounded-2xl p-6">
      <div className="mb-4 flex items-center justify-between gap-4">
        <h2 className="text-lg font-semibold text-[var(--on-surface)]">
          Tactical Tendencies
        </h2>
        <span className="material-symbols-outlined text-[var(--secondary)]">
          insights
        </span>
      </div>

      <div className="flex flex-1 flex-col justify-between gap-4">
        <div className="flex flex-1 flex-col justify-center space-y-2">
          <div className="flex justify-between text-sm font-semibold">
            <span className="text-[var(--on-surface-variant)]">Solid</span>
            <span className="text-[var(--primary)]">Aggressive</span>
          </div>
          <div className="relative h-4 w-full overflow-hidden rounded-full bg-[var(--surface-container)]">
            <div
              className="absolute left-0 top-0 h-full rounded-full bg-[var(--primary)] transition-all duration-1000 ease-out"
              style={{ width: `${clampedScore}%` }}
            />
            <div className="absolute left-1/2 top-0 h-full w-[2px] bg-[var(--surface-container-lowest)] opacity-70" />
          </div>
          <p className="mt-2 text-center text-xs leading-5 text-[var(--on-surface-variant)]">
            {aggressionSummary(clampedScore)}
          </p>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-2">
            <span className="block text-xs font-semibold text-[var(--on-surface-variant)]">
              Initiative
            </span>
            <span className="text-sm font-bold text-[var(--primary)]">
              {forcingMoveLabel(forcingMoveRate)}
            </span>
          </div>
          <div className="rounded-lg border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-3 py-2">
            <span className="block text-xs font-semibold text-[var(--on-surface-variant)]">
              Risk Taking
            </span>
            <span className="text-sm font-bold text-[var(--primary)]">
              {formatRisk(riskTakingStyle)}
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}

export default function BehaviorDashboard({ model }: BehaviorDashboardProps) {
  const {
    tactical_motif_rates: motifs,
    advanced_tactical_motif_rates: advancedMotifs,
    strategic_patterns: s,
    conversion_issues: c,
    decision_profile: d,
  } = model;
  const motifRates = motifs ?? ({} as BehaviorModel["tactical_motif_rates"]);
  const motifEntries = MOTIF_ORDER.map((key) => [key, motifRates[key] ?? 0] as const);
  const advancedMotifRates =
    advancedMotifs ?? ({} as NonNullable<BehaviorModel["advanced_tactical_motif_rates"]>);
  const advancedMotifEntries = ADVANCED_MOTIF_ORDER.map(
    (key) => [key, advancedMotifRates[key] ?? 0] as const,
  );
  // const weaknessInsights = model.weakness_insights ?? [];
  // const strengthInsights = model.strength_insights ?? [];

  return (
    <div className="space-y-6">
      <p className="text-center text-sm text-[var(--on-surface-variant)]">
        Based on {model.total_games} stored game{model.total_games === 1 ? "" : "s"} · rule-based
        heuristics from your moves and Stockfish evals
      </p>

      <div className="grid items-stretch gap-6 lg:grid-cols-4">
        <div className="lg:col-span-3">
          <SectionCard
            title="Strategic & Conversion Patterns"
            accentClass="text-[var(--primary)]"
            className="h-full"
          >
            <MetricRow
              label="Development delay rate"
              value={formatRate(s.development_delay_rate)}
            />
            <MetricRow label="King safety issues" value={formatRate(s.king_safety_issues)} />
            <MetricRow label="Center control issues" value={formatRate(s.center_control_issues)} />
            <MetricRow
              label="Won positions lost rate"
              value={formatRate(c.won_positions_lost_rate)}
            />
            <MetricRow
              label="Drawn positions lost rate"
              value={formatRate(c.drawn_positions_lost_rate ?? 0)}
            />
          </SectionCard>
        </div>
        <div className="lg:col-span-1">
          <TacticalTendenciesCard
            aggressivenessScore={d.aggressiveness_score}
            forcingMoveRate={d.forcing_move_rate ?? 0}
            riskTakingStyle={d.risk_taking_style}
          />
        </div>
      </div>

      <SectionCard title="Tactical motifs" accentClass="text-[var(--secondary)]">
        <p className="text-sm text-[var(--on-surface-variant)]">
          Share of stored games where each engine-backed tactic flag appears at
          least once.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {motifEntries.map(([key, value]) => (
            <Link
              key={key}
              href={`/behavior/motifs/${key}`}
              className="group rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-3 transition hover:border-[var(--primary)] hover:bg-[var(--surface-container)]"
            >
              <p className="text-sm font-semibold text-[var(--on-surface)]">
                {MOTIF_LABELS[key]}
              </p>
              <div className="mt-1 flex items-center justify-between gap-3 text-xs text-[var(--on-surface-variant)]">
                <span>{formatRateLabel(value)} of games</span>
                <span className="font-semibold text-[var(--secondary)] transition group-hover:text-[var(--primary)]">
                  View games →
                </span>
              </div>
            </Link>
          ))}
        </div>
      </SectionCard>

      <SectionCard title="Advanced tactical motifs" accentClass="text-[var(--primary)]">
        <p className="text-sm text-[var(--on-surface-variant)]">
          Share of stored games where deeper tactical themes appear at least once.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {advancedMotifEntries.map(([key, value]) => (
            <Link
              key={key}
              href={`/behavior/motifs/${key}`}
              className="group rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-3 transition hover:border-[var(--primary)] hover:bg-[var(--surface-container)]"
            >
              <p className="text-sm font-semibold text-[var(--on-surface)]">
                {ADVANCED_MOTIF_LABELS[key]}
              </p>
              <div className="mt-1 flex items-center justify-between gap-3 text-xs text-[var(--on-surface-variant)]">
                <span>{formatRateLabel(value)} of games</span>
                <span className="font-semibold text-[var(--secondary)] transition group-hover:text-[var(--primary)]">
                  View games →
                </span>
              </div>
            </Link>
          ))}
        </div>
      </SectionCard>

      {/* <SectionCard title="Decision profile" accentClass="text-[var(--primary)]">
        <MetricRow
          label="Aggressiveness score"
          value={`${d.aggressiveness_score} / 100`}
        />
        <MetricRow label="Risk-taking style" value={formatRisk(d.risk_taking_style)} />
        <MetricRow label="Common loss phase" value={formatPhase(d.common_loss_phase)} />
      </SectionCard> */}

      {/* <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title="Top behavioral issues" accentClass="text-[var(--blunder-red)]">
          {weaknessInsights.length > 0 ? (
            <div className="space-y-3">
              {weaknessInsights.map((insight) => (
                <InsightCard key={insight.key} insight={insight} tone="weakness" />
              ))}
            </div>
          ) : (
            <ul className="space-y-2">
              {model.top_behavioral_issues.map((item) => (
                <li
                  key={item}
                  className="rounded-xl border border-[var(--blunder-red)] bg-[var(--surface-container-lowest)] px-4 py-3 text-sm text-[var(--on-surface)]"
                >
                  {item}
                </li>
              ))}
            </ul>
          )}
        </SectionCard>

        <SectionCard title="Strength behaviors" accentClass="text-[var(--primary)]">
          {strengthInsights.length > 0 ? (
            <div className="space-y-3">
              {strengthInsights.map((insight) => (
                <InsightCard key={insight.key} insight={insight} tone="strength" />
              ))}
            </div>
          ) : model.top_strength_behaviors.length === 0 ? (
            <p className="text-sm text-[var(--on-surface-variant)]">No strengths identified yet.</p>
          ) : (
            <ul className="space-y-2">
              {model.top_strength_behaviors.map((item) => (
                <li
                  key={item}
                  className="rounded-xl border border-[var(--win-sage)] bg-[var(--surface-container-lowest)] px-4 py-3 text-sm text-[var(--on-surface)]"
                >
                  {item}
                </li>
              ))}
            </ul>
          )}
        </SectionCard>
      </div> */}
    </div>
  );
}
