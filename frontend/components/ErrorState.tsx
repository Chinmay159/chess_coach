interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export default function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div
      className="premium-panel rounded-2xl px-6 py-5"
      role="alert"
    >
      <p className="font-semibold text-[var(--blunder-red)]">Something went wrong</p>
      <p className="mt-2 text-sm text-[var(--on-surface-variant)]">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg bg-[var(--blunder-red)] px-4 py-2 text-sm font-semibold text-white transition hover:opacity-90"
        >
          Try again
        </button>
      )}
    </div>
  );
}
