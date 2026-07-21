"use client";

import type { PlayerInsight, PlayerProfile } from "@/types/profile";
import ErrorTrendChart from "@/components/ErrorTrendChart";

interface ProfileDashboardProps {
  profile: PlayerProfile;
}

function StatCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <div className="premium-panel rounded-2xl p-5">
      <p className="text-xs font-semibold uppercase tracking-wider text-[var(--on-surface-variant)]">
        {label}
      </p>
      <p className="mt-2 text-2xl font-bold text-[var(--on-surface)]">{value}</p>
      {hint && <p className="mt-1 text-xs text-[var(--on-surface-variant)]">{hint}</p>}
    </div>
  );
}

function formatTrend(trend: string): string {
  return trend
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function InsightCard({
  insight,
  tone,
}: {
  insight: PlayerInsight;
  tone: "strength" | "weakness" | "emerging";
}) {
  const borderClass =
    tone === "strength"
      ? "border-[var(--win-sage)]"
      : tone === "emerging"
        ? "border-[var(--outline-variant)]"
        : "border-[var(--blunder-red)]";
  const accentClass =
    tone === "strength" || tone === "emerging" ? "text-[var(--primary)]" : "text-[var(--blunder-red)]";
  const showTrend = tone !== "emerging" && insight.trend !== "insufficient_data";

  return (
    <article className={`rounded-xl border ${borderClass} bg-[var(--surface-container-lowest)] px-4 py-3`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className={`text-sm font-bold ${accentClass}`}>{insight.title}</h4>
        {showTrend && (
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

function InsightListCard({
  title,
  insights,
  emptyMessage,
  accentClass,
  tone,
}: {
  title: string;
  insights: PlayerInsight[];
  emptyMessage: string;
  accentClass: string;
  tone: "strength" | "weakness";
}) {
  return (
    <div className="premium-panel rounded-2xl p-6">
      <h3 className={`text-lg font-semibold ${accentClass}`}>{title}</h3>
      {insights.length > 0 ? (
        <div className="mt-4 space-y-3">
          {insights.map((insight) => (
            <InsightCard key={insight.key} insight={insight} tone={tone} />
          ))}
        </div>
      ) : (
        <p className="mt-3 text-sm text-[var(--on-surface-variant)]">{emptyMessage}</p>
      )}
    </div>
  );
}

function formatRate(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

function conversionValue(profile: PlayerProfile): string {
  const conversion = profile.winning_position_conversion;
  if (!conversion || conversion.eligible_games === 0 || conversion.rate == null) {
    return "Not enough information";
  }
  return formatRate(conversion.rate);
}

function conversionHint(profile: PlayerProfile): string {
  const conversion = profile.winning_position_conversion;
  if (!conversion || conversion.eligible_games === 0 || conversion.rate == null) {
    return "No analyzed games yet where you reached a clearly winning position";
  }
  return `Won ${conversion.converted_games} of ${conversion.eligible_games} games where you reached a clearly winning position`;
}

function MetricTile({
  label,
  value,
  subtext,
  accent = false,
}: {
  label: string;
  value: string;
  subtext?: string;
  accent?: boolean;
}) {
  return (
    <div className="rounded-2xl border border-[var(--outline-variant)] bg-[var(--surface-cream)] p-4 text-center">
      <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--on-surface-variant)]">
        {label}
      </p>
      <p
        className={`mt-2 font-display text-[28px] font-bold leading-none ${
          accent ? "text-[var(--primary)]" : "text-[var(--on-surface)]"
        }`}
      >
        {value}
      </p>
      {subtext && (
        <p className="mt-2 text-xs text-[var(--on-surface-variant)]">{subtext}</p>
      )}
    </div>
  );
}

export default function ProfileDashboard({ profile }: ProfileDashboardProps) {
  const phaseLabel =
    profile.most_common_phase_of_loss.charAt(0).toUpperCase() +
    profile.most_common_phase_of_loss.slice(1);
  const winRate = formatRate(profile.win_rate ?? 0);
  const mostCommonMistake =
    profile.most_common_mistake ?? (profile.total_games > 0 ? "Recalculating" : "Not enough data");
  const strengthInsights = profile.strength_insights ?? [];
  const weaknessInsights = profile.weakness_insights ?? [];
  const emergingInsights = profile.emerging_insights ?? [];

  return (
    <div className="space-y-8">
      <section className="premium-panel overflow-hidden rounded-3xl">
        <div className="flex items-start justify-between gap-4 border-b border-[var(--outline-variant)] px-6 py-5 sm:px-8">
          <div>
            <h2 className="font-display text-[24px] font-bold text-[var(--primary)]">
              Performance Stats
            </h2>
            <p className="mt-1 text-sm text-[var(--on-surface-variant)]">
              Overview of your strategic mastery
            </p>
          </div>
          <div className="rounded-xl bg-[color-mix(in_srgb,var(--primary)_10%,transparent)] p-3 text-[var(--primary)]">
            <span className="material-symbols-outlined">monitoring</span>
          </div>
        </div>
        <div className="grid gap-4 p-6 sm:grid-cols-3">
          <MetricTile
            label="Win Rate"
            value={winRate}
            accent
          />
          <MetricTile
            label="Avg centipawn loss"
            value={profile.avg_centipawn_loss.toFixed(1)}

          />
          <MetricTile
            label="Total Games"
            value={String(profile.total_games)}

          />
        </div>
      </section>

      <section>
        <h2 className="text-lg font-bold text-[var(--on-surface)]">Overview</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard
            label="Most common mistake"
            value={mostCommonMistake}
            hint="Most frequent mistake theme across your analyzed games"
          />
          <StatCard
            label="Winning position conversion"
            value={conversionValue(profile)}
            hint={conversionHint(profile)}
          />
          <StatCard
            label="Most losses in"
            value={phaseLabel}
            hint="Phase with the most flagged errors"
          />
          <StatCard
            label="Blunder rate"
            value={formatRate(profile.blunder_rate)}
            hint="Blunders per player move"
          />
          <StatCard
            label="Mistake rate"
            value={formatRate(profile.mistake_rate)}
            hint="Mistakes per player move"
          />
          <StatCard
            label="Inaccuracy rate"
            value={formatRate(profile.inaccuracy_rate)}
            hint="Inaccuracies per player move"
          />
        </div>
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <InsightListCard
          title="Strengths"
          insights={strengthInsights}
          emptyMessage="No evidence-backed strengths yet."
          accentClass="text-[var(--primary)]"
          tone="strength"
        />
        <InsightListCard
          title="Weaknesses"
          insights={weaknessInsights}
          emptyMessage="No evidence-backed weaknesses yet."
          accentClass="text-[var(--blunder-red)]"
          tone="weakness"
        />
      </section>

      {emergingInsights.length > 0 && (
        <section className="premium-panel rounded-2xl p-6">
          <h3 className="text-lg font-semibold text-[var(--primary)]">Emerging Patterns</h3>
          <div className="mt-4 grid gap-3 lg:grid-cols-2">
            {emergingInsights.map((insight) => (
              <InsightCard key={insight.key} insight={insight} tone="emerging" />
            ))}
          </div>
        </section>
      )}

      <ErrorTrendChart trend={profile.error_trend} />
    </div>
  );
}
