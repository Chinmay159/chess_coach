export default function LoadingState() {
  return (
    <div className="flex flex-col items-center justify-center gap-4 rounded-xl border border-slate-700/60 bg-slate-900/50 px-8 py-12">
      <div
        className="h-10 w-10 animate-spin rounded-full border-2 border-slate-600 border-t-emerald-400"
        role="status"
        aria-label="Analyzing game"
      />
      <div className="text-center">
        <p className="text-lg font-medium text-slate-100">Analyzing your game</p>
        <p className="mt-1 max-w-sm text-sm text-slate-400">
          Stockfish is reviewing every move. Longer games can take a minute or two.
        </p>
      </div>
    </div>
  );
}
