import { cn } from "@/lib/utils";

interface WayfoldLogoProps {
  compact?: boolean;
  className?: string;
}

export function WayfoldLogo({ compact = false, className }: WayfoldLogoProps) {
  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <svg
        width="28"
        height="28"
        viewBox="0 0 28 28"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect
          x="1"
          y="1"
          width="26"
          height="26"
          rx="7"
          fill="var(--wf-primary)"
        />
        <path
          d="M7 9.5L11.5 18.5L14 13.5L16.5 18.5L21 9.5"
          stroke="var(--wf-text-inverse)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M14 13.5L17.5 9.5"
          stroke="var(--wf-accent)"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </svg>
      {!compact ? (
        <div className="flex flex-col leading-none">
          <span className="font-heading text-[15px] font-bold tracking-tight text-[var(--wf-primary)]">
            Wayfold
          </span>
          <span className="text-[10px] font-medium tracking-wide text-[var(--wf-text-muted)]">
            Operations OS
          </span>
        </div>
      ) : null}
    </div>
  );
}
