import type { BehaviorModel } from "@/types/behavior";

interface BehaviorDashboardProps {
  model: BehaviorModel;
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-b border-emerald-900/10 py-2 last:border-0">
      <span className="text-sm text-stone-600">{label}</span>
      <span className="font-mono text-sm font-semibold text-stone-900">{value}</span>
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
    <section className="rounded-2xl border border-emerald-800/15 bg-white/85 p-6 shadow-lg shadow-emerald-950/10">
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

export default function BehaviorDashboard({ model }: BehaviorDashboardProps) {
  const { tactical_patterns: t, strategic_patterns: s, conversion_issues: c, decision_profile: d } =
    model;

  return (
    <div className="space-y-6">
      <p className="text-center text-sm text-stone-500">
        Based on {model.total_games} stored game{model.total_games === 1 ? "" : "s"} · rule-based
        heuristics from your moves and Stockfish evals
      </p>

      <SectionCard title="Tactical patterns" accentClass="text-amber-700">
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

      <SectionCard title="Strategic patterns" accentClass="text-blue-700">
        <MetricRow
          label="Development delay rate"
          value={formatRate(s.development_delay_rate)}
        />
        <MetricRow label="King safety issues" value={formatRate(s.king_safety_issues)} />
        <MetricRow label="Center control issues" value={formatRate(s.center_control_issues)} />
      </SectionCard>

      <SectionCard title="Conversion issues" accentClass="text-orange-700">
        <MetricRow
          label="Won positions lost rate"
          value={formatRate(c.won_positions_lost_rate)}
        />
      </SectionCard>

      <SectionCard title="Decision profile" accentClass="text-emerald-800">
        <MetricRow
          label="Aggressiveness score"
          value={`${d.aggressiveness_score} / 100`}
        />
        <MetricRow label="Risk-taking style" value={formatRisk(d.risk_taking_style)} />
        <MetricRow label="Common loss phase" value={formatPhase(d.common_loss_phase)} />
      </SectionCard>

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard title="Top behavioral issues" accentClass="text-red-700">
          <ul className="space-y-2">
            {model.top_behavioral_issues.map((item) => (
              <li
                key={item}
                className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900"
              >
                {item}
              </li>
            ))}
          </ul>
        </SectionCard>

        <SectionCard title="Strength behaviors" accentClass="text-emerald-800">
          {model.top_strength_behaviors.length === 0 ? (
            <p className="text-sm text-stone-500">No strengths identified yet.</p>
          ) : (
            <ul className="space-y-2">
              {model.top_strength_behaviors.map((item) => (
                <li
                  key={item}
                  className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-950"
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
