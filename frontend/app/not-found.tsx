import Link from "next/link";

export default function NotFound() {
  return (
    <main className="page-shell">
      <section className="premium-panel rounded-2xl p-8">
        <p className="text-sm font-semibold uppercase tracking-[0.14em] text-[var(--primary)]">
          Not found
        </p>
        <h1 className="font-display mt-3 text-3xl font-bold text-[var(--primary)]">
          This page does not exist
        </h1>
        <p className="mt-3 max-w-xl text-[var(--on-surface-variant)]">
          The page may have moved, or the link may be incorrect.
        </p>
        <Link
          href="/"
          className="mt-6 inline-flex rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-bold text-white transition hover:brightness-110"
        >
          Back to analysis
        </Link>
      </section>
    </main>
  );
}
