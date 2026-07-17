import type { PlayerProfile } from "@/types/profile";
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
    <div className="rounded-xl border border-slate-700/60 bg-slate-900/40 p-5">
      <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
        {label}
      </p>
      <p className="mt-2 text-2xl font-semibold text-slate-100">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

function ListCard({
  title,
  items,
  emptyMessage,
  accentClass,
}: {
  title: string;
  items: string[];
  emptyMessage: string;
  accentClass: string;
}) {
  return (
    <div className="rounded-xl border border-slate-700/60 bg-slate-900/40 p-6">
      <h3 className={`text-lg font-semibold ${accentClass}`}>{title}</h3>
      {items.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">{emptyMessage}</p>
      ) : (
        <ul className="mt-4 space-y-2">
          {items.map((item) => (
            <li
              key={item}
              className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-4 py-3 text-sm text-slate-200"
            >
              {item}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function formatRate(rate: number): string {
  return `${(rate * 100).toFixed(1)}%`;
}

export default function ProfileDashboard({ profile }: ProfileDashboardProps) {
  const phaseLabel =
    profile.most_common_phase_of_loss.charAt(0).toUpperCase() +
    profile.most_common_phase_of_loss.slice(1);

  return (
    <div className="space-y-8">
      <section>
        <h2 className="text-lg font-semibold text-slate-100">Overview</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard label="Games analyzed" value={String(profile.total_games)} />
          <StatCard
            label="Avg centipawn loss / move"
            value={`${profile.avg_centipawn_loss} cp`}
            hint="Across all stored games"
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
        <ListCard
          title="Strengths"
          items={profile.strengths}
          emptyMessage="No strengths identified yet."
          accentClass="text-emerald-300"
        />
        <ListCard
          title="Weaknesses"
          items={profile.weaknesses}
          emptyMessage="No weaknesses identified yet."
          accentClass="text-orange-300"
        />
      </section>

      <ListCard
        title="Common patterns"
        items={profile.common_patterns}
        emptyMessage="No patterns detected."
        accentClass="text-sky-300"
      />

      <ErrorTrendChart trend={profile.error_trend} />
    </div>
  );
}
