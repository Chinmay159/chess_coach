interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export default function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div
      className="rounded-xl border border-red-500/40 bg-red-950/30 px-6 py-5"
      role="alert"
    >
      <p className="font-medium text-red-200">Something went wrong</p>
      <p className="mt-2 text-sm text-red-100/90">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg bg-red-500/20 px-4 py-2 text-sm font-medium text-red-100 transition hover:bg-red-500/30"
        >
          Try again
        </button>
      )}
    </div>
  );
}
