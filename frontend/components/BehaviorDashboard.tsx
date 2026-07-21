import Link from "next/link";

import type {
  BehaviorModel,
  GameStateStyle,
  PlayStyleProfile,
  StyleDimension,
  StyleRateMetric,
} from "@/types/behavior";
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

function formatRateLabel(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

function formatConfidence(confidence: number): string {
  if (confidence >= 0.7) {
    return "high confidence";
  }
  if (confidence >= 0.4) {
    return "medium confidence";
  }
  return "low confidence";
}

function levelLabel(rate: number): string {
  if (rate >= 0.67) {
    return "High";
  }
  if (rate >= 0.34) {
    return "Moderate";
  }
  return "Low";
}

function DimensionCard({ label, metric }: { label: string; metric: StyleDimension }) {
  const clampedScore = Math.max(0, Math.min(100, metric.score));
  const rate = clampedScore / 100;

  return (
    <div className="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-[var(--on-surface)]">{label}</h3>
        <span className="font-mono text-sm font-bold text-[var(--primary)]">{formatRate(rate)}</span>
      </div>
      <div className="mt-3 h-3 overflow-hidden rounded-full bg-[var(--surface-container)]">
        <div className="h-full rounded-full bg-[var(--primary)]" style={{ width: `${clampedScore}%` }} />
      </div>
      <p className="mt-2 text-xs font-semibold text-[var(--on-surface)]">{levelLabel(rate)}</p>
      <p className="mt-1 text-xs text-[var(--on-surface-variant)]">
        Based on {metric.evidence_count} qualifying decisions across {metric.games_with_evidence} games · {formatConfidence(metric.confidence)}
      </p>
    </div>
  );
}

function RateCard({ label, metric }: { label: string; metric: StyleRateMetric }) {
  const rate = metric.opportunities > 0 ? metric.rate : 0;
  const clampedScore = Math.max(0, Math.min(100, rate * 100));

  return (
    <div className="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-[var(--on-surface)]">{label}</h3>
        <span className="font-mono text-sm font-bold text-[var(--primary)]">
          {metric.opportunities > 0 ? formatRate(metric.rate) : "N/A"}
        </span>
      </div>
      <div className="mt-3 h-3 overflow-hidden rounded-full bg-[var(--surface-container)]">
        <div className="h-full rounded-full bg-[var(--primary)]" style={{ width: `${clampedScore}%` }} />
      </div>
      <p className="mt-2 text-xs font-semibold text-[var(--on-surface)]">
        {metric.opportunities > 0 ? levelLabel(rate) : "Not enough information"}
      </p>
    </div>
  );
}

function StateMetricRow({
  label,
  choices,
  opportunities,
}: {
  label: string;
  choices: number;
  opportunities: number;
}) {
  return (
    <div className="flex items-center justify-between gap-3 border-b border-[var(--outline-variant)] py-2 last:border-0">
      <span className="text-sm text-[var(--on-surface-variant)]">{label}</span>
      <span className="text-right text-sm font-semibold text-[var(--on-surface)]">
        {opportunities > 0 ? `${choices} of ${opportunities}` : "Not enough information"}
      </span>
    </div>
  );
}

function stateSummary(label: string, state: GameStateStyle): string | null {
  const pieces: string[] = [];
  if (state.simplification_opportunities >= 3) {
    pieces.push(state.simplification_rate >= 0.55 ? "simplify often" : "keep complexity");
  }
  if (state.initiative_opportunities >= 3) {
    pieces.push(state.initiative_rate >= 0.55 ? "seek initiative" : "choose quieter play");
  }
  if (state.risk_opportunities >= 3) {
    pieces.push(state.risk_rate >= 0.35 ? "accept risk" : "stay risk-conscious");
  }
  if (pieces.length === 0) {
    return null;
  }
  return `When ${label.toLowerCase()}, you ${pieces.slice(0, 2).join(" and ")}.`;
}

function GameStateColumn({ label, state }: { label: string; state: GameStateStyle }) {
  const summary = stateSummary(label, state);
  return (
    <div className="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] p-4">
      <h3 className="text-sm font-semibold text-[var(--on-surface)]">{label}</h3>
      {summary && <p className="mt-2 text-xs text-[var(--on-surface-variant)]">{summary}</p>}
      <div className="mt-3 space-y-1">
        <StateMetricRow label="Simplification" choices={state.simplification_choices} opportunities={state.simplification_opportunities} />
        <StateMetricRow label="Forcing play" choices={state.forcing_move_choices} opportunities={state.forcing_move_opportunities} />
        <StateMetricRow label="Risk taking" choices={state.risk_choices} opportunities={state.risk_opportunities} />
        <StateMetricRow label="Initiative" choices={state.initiative_choices} opportunities={state.initiative_opportunities} />
        <StateMetricRow label="Tactical play" choices={state.tactical_choices} opportunities={state.tactical_opportunities} />
        {label === "Losing" && <StateMetricRow label="Counterplay" choices={state.counterplay_choices} opportunities={state.counterplay_opportunities} />}
      </div>
      <p className="mt-3 text-xs text-[var(--on-surface-variant)]">
        Confidence: {formatConfidence(state.confidence)}
      </p>
    </div>
  );
}

function StyleSummaryCard({ playStyle }: { playStyle?: PlayStyleProfile }) {
  if (!playStyle) {
    return null;
  }

  return (
    <SectionCard title="Style Summary" accentClass="text-[var(--primary)]">
      <p className="text-xl font-bold leading-snug text-[var(--on-surface)]">
        {playStyle.style_summary}
      </p>
    </SectionCard>
  );
}

function PlayStyleSections({ playStyle }: { playStyle?: PlayStyleProfile }) {
  if (!playStyle) {
    return null;
  }
  const core = playStyle.core_dimensions;
  const tendencies = playStyle.decision_tendencies;
  const states = playStyle.game_state_behavior;

  return (
    <>
      <SectionCard title="Core Style Dimensions" accentClass="text-[var(--primary)]">
        <p className="mb-4 text-sm text-[var(--on-surface-variant)]">
          Broad tendencies across your games.
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <DimensionCard label="Aggressiveness" metric={core.aggressiveness} />
          <DimensionCard label="Initiative Seeking" metric={core.initiative_seeking} />
          <DimensionCard label="Risk Taking" metric={core.risk_taking} />
          <DimensionCard label="Tactical Preference" metric={core.tactical_preference} />
        </div>
      </SectionCard>

      <SectionCard title="Decision-Making Tendencies" accentClass="text-[var(--primary)]">
        <p className="mb-4 text-sm text-[var(--on-surface-variant)]">
          Repeated choices you make when a relevant voluntary option exists.
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <RateCard label="Simplification" metric={tendencies.simplification} />
          <RateCard label="Queen Trades" metric={tendencies.queen_trades} />
          <RateCard label="Forcing Moves" metric={tendencies.forcing_moves} />
          <RateCard label="Sacrifices" metric={tendencies.sacrifice_tendency} />
          <RateCard label="Counterplay" metric={tendencies.counterplay} />
        </div>
      </SectionCard>

      <SectionCard title="Game-State Behavior" accentClass="text-[var(--primary)]">
        <p className="mb-4 text-sm text-[var(--on-surface-variant)]">
          How your decisions change when you are winning, equal, or losing.
        </p>
        <div className="grid gap-3 lg:grid-cols-3">
          <GameStateColumn label="Winning" state={states.ahead} />
          <GameStateColumn label="Equal" state={states.equal} />
          <GameStateColumn label="Losing" state={states.behind} />
        </div>
      </SectionCard>
    </>
  );
}

export default function BehaviorDashboard({ model }: BehaviorDashboardProps) {
  const {
    tactical_motif_rates: motifs,
    advanced_tactical_motif_rates: advancedMotifs,
    strategic_patterns: s,
    conversion_issues: c,
    play_style: playStyle,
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

      <StyleSummaryCard playStyle={playStyle} />

      <SectionCard
        title="Strategic & Conversion Patterns"
        accentClass="text-[var(--primary)]"
      >
        <p className="mb-4 text-sm text-[var(--on-surface-variant)]">
          Performance-related strategic outcomes. These are separate from neutral style tendencies.
        </p>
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

      <PlayStyleSections playStyle={playStyle} />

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
