export default function LoadingState() {
  return (
    <div className="flex flex-col items-center justify-center gap-4 rounded-2xl border border-emerald-800/15 bg-white/85 px-8 py-12 shadow-lg shadow-emerald-950/10">
      <div
        className="h-10 w-10 animate-spin rounded-full border-2 border-emerald-100 border-t-emerald-700"
        role="status"
        aria-label="Analyzing game"
      />
      <div className="text-center">
        <p className="text-lg font-semibold text-stone-900">Analyzing your game</p>
        <p className="mt-1 max-w-sm text-sm text-stone-600">
          Stockfish is reviewing every move. Longer games can take a minute or two.
        </p>
      </div>
    </div>
  );
}
