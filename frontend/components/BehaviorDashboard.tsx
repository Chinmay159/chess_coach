import type { BehaviorModel } from "@/types/behavior";

interface BehaviorDashboardProps {
  model: BehaviorModel;
}

const MOTIF_LABELS: Record<keyof BehaviorModel["tactical_motif_rates"], string> = {
  fork: "Fork",
  pin: "Pin",
  skewer: "Skewer",
  double_attack: "Double Attack",
  discovered_attack: "Discovered Attack",
  discovered_check: "Discovered Check",
  double_check: "Double Check",
  deflection: "Deflection",
  decoy_attraction: "Decoy / Attraction",
  removal_of_defender: "Removal of the Defender",
  overloading: "Overloading",
  interference: "Interference",
  clearance: "Clearance",
  zwischenzug: "Zwischenzug / Intermediate Move",
  trapped_piece: "Trapped Piece",
  hanging_piece: "Hanging Piece",
  back_rank_tactic: "Back-Rank Tactic",
  mating_net: "Mating Net",
  promotion_tactic: "Promotion Tactic",
  sacrifice: "Sacrifice",
};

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
  children,
}: {
  title: string;
  accentClass: string;
  children: React.ReactNode;
}) {
  return (
    <section className="premium-panel rounded-2xl p-6">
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

export default function BehaviorDashboard({ model }: BehaviorDashboardProps) {
  const {
    tactical_patterns: t,
    tactical_motif_rates: motifs,
    strategic_patterns: s,
    conversion_issues: c,
    decision_profile: d,
  } = model;
  const motifRates = motifs ?? ({} as BehaviorModel["tactical_motif_rates"]);
  const motifEntries = Object.entries(motifRates) as [
    keyof BehaviorModel["tactical_motif_rates"],
    number,
  ][];
  const topMotifs = [...motifEntries]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 6);

  return (
    <div className="space-y-6">
      <p className="text-center text-sm text-[var(--on-surface-variant)]">
        Based on {model.total_games} stored game{model.total_games === 1 ? "" : "s"} · rule-based
        heuristics from your moves and Stockfish evals
      </p>

      <SectionCard title="Tactical patterns" accentClass="text-[var(--primary)]">
        <MetricRow
          label="Hanging piece frequency"
          value={formatRate(t.hanging_piece_frequency)}
        />
        <MetricRow
          label="Missed tactical opportunities"
          value={formatRate(t.missed_tactical_opportunities)}
        />
        <MetricRow
          label="Missed mate opportunities"
          value={formatRate(t.missed_mate_opportunities ?? 0)}
        />
        <MetricRow
          label="Fork-related blunders"
          value={formatRate(t.fork_related_blunders)}
        />
      </SectionCard>

      <SectionCard title="Tactical motifs" accentClass="text-[var(--secondary)]">
        <p className="text-sm text-[var(--on-surface-variant)]">
          Approximate motif rate per player move, derived from the current board-state
          and engine output.
        </p>
        <div className="mt-4 grid gap-3 sm:grid-cols-2">
          {topMotifs.map(([key, value]) => (
            <div
              key={key}
              className="rounded-xl border border-[var(--outline-variant)] bg-[var(--surface-container-lowest)] px-4 py-3"
            >
              <p className="text-sm font-semibold text-[var(--on-surface)]">
                {MOTIF_LABELS[key]}
              </p>
              <p className="mt-1 text-xs text-[var(--on-surface-variant)]">
                {formatRateLabel(value)}
              </p>
            </div>
          ))}
        </div>
      </SectionCard>

      <SectionCard title="Strategic patterns" accentClass="text-[var(--secondary)]">
        <MetricRow
          label="Development delay rate"
          value={formatRate(s.development_delay_rate)}
        />
        <MetricRow label="King safety issues" value={formatRate(s.king_safety_issues)} />
        <MetricRow label="Center control issues" value={formatRate(s.center_control_issues)} />
      </SectionCard>

      <SectionCard title="Conversion issues" accentClass="text-[var(--blunder-red)]">
        <MetricRow
          label="Won positions lost rate"
          value={formatRate(c.won_positions_lost_rate)}
        />
      </SectionCard>

      <SectionCard title="Decision profile" accentClass="text-[var(--primary)]">
        <MetricRow
          label="Aggressiveness score"
          value={`${d.aggressiveness_score} / 100`}
        />
        <MetricRow label="Risk-taking style" value={formatRisk(d.risk_taking_style)} />
        <MetricRow label="Common loss phase" value={formatPhase(d.common_loss_phase)} />
      </SectionCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title="Top behavioral issues" accentClass="text-[var(--blunder-red)]">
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
        </SectionCard>

        <SectionCard title="Strength behaviors" accentClass="text-[var(--primary)]">
          {model.top_strength_behaviors.length === 0 ? (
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
      </div>
    </div>
  );
}
