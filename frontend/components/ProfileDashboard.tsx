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
    <div className="rounded-2xl border border-emerald-800/15 bg-white/85 p-5 shadow-lg shadow-emerald-950/10">
      <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
        {label}
      </p>
      <p className="mt-2 text-2xl font-bold text-stone-950">{value}</p>
      {hint && <p className="mt-1 text-xs text-stone-500">{hint}</p>}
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
    <div className="rounded-2xl border border-emerald-800/15 bg-white/85 p-6 shadow-lg shadow-emerald-950/10">
      <h3 className={`text-lg font-semibold ${accentClass}`}>{title}</h3>
      {items.length === 0 ? (
        <p className="mt-3 text-sm text-stone-500">{emptyMessage}</p>
      ) : (
        <ul className="mt-4 space-y-2">
          {items.map((item) => (
            <li
              key={item}
              className="rounded-xl border border-emerald-900/10 bg-emerald-50/50 px-4 py-3 text-sm text-stone-800"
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
        <h2 className="text-lg font-bold text-stone-950">Overview</h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard label="Games analyzed" value={String(profile.total_games)} />
          <StatCard
            label="Spectacular moves"
            value={String(profile.spectacular_moves ?? 0)}
            hint="Brilliant-style sacrifices found in your games"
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
          accentClass="text-emerald-800"
        />
        <ListCard
          title="Weaknesses"
          items={profile.weaknesses}
          emptyMessage="No weaknesses identified yet."
          accentClass="text-orange-700"
        />
      </section>

      <ListCard
        title="Common patterns"
        items={profile.common_patterns}
        emptyMessage="No patterns detected."
        accentClass="text-blue-700"
      />

      <ErrorTrendChart trend={profile.error_trend} />
    </div>
  );
}
