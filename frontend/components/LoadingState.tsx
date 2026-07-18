export default function LoadingState() {
  return (
    <div className="premium-panel flex flex-col items-center justify-center gap-4 rounded-2xl px-8 py-12">
      <div
        className="h-10 w-10 animate-spin rounded-full border-2 border-[var(--outline-variant)] border-t-[var(--primary)]"
        role="status"
        aria-label="Analyzing game"
      />
      <div className="text-center">
        <p className="text-lg font-semibold text-[var(--on-surface)]">Analyzing your game</p>
        <p className="mt-1 max-w-sm text-sm text-[var(--on-surface-variant)]">
          Stockfish is reviewing every move. Longer games can take a minute or two.
        </p>
      </div>
    </div>
  );
}
