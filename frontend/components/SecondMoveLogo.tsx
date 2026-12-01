interface SecondMoveLogoProps {
  className?: string;
  compact?: boolean;
}

export default function SecondMoveLogo({
  className = "",
  compact = false,
}: SecondMoveLogoProps) {
  return (
    <span className={`inline-flex items-center gap-3 ${className}`}>
      <span
        aria-hidden="true"
        className={`${compact ? "h-8 w-8 rounded-lg" : "h-10 w-10 rounded-lg"} flex shrink-0 items-center justify-center bg-[#a1d494] text-[#002201] ring-1 ring-[#355a2b]`}
      >
        <span className="material-symbols-outlined text-[24px]">chess</span>
      </span>
      <span
        className={`${compact ? "text-xl" : "text-2xl"} font-display font-bold tracking-tight text-[var(--primary)]`}
      >
        SecondMove
      </span>
    </span>
  );
}
