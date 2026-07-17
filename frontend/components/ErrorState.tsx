interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export default function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div
      className="rounded-2xl border border-red-200 bg-red-50 px-6 py-5 shadow-sm"
      role="alert"
    >
      <p className="font-semibold text-red-800">Something went wrong</p>
      <p className="mt-2 text-sm text-red-700">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 rounded-lg bg-red-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-600"
        >
          Try again
        </button>
      )}
    </div>
  );
}
