import { AlertCircle, CheckCircle2, Clock, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";

const STATUS_STYLES: Record<
  string,
  { label: string; classes: string; Icon: typeof CheckCircle2 }
> = {
  succeeded: {
    label: "Succeeded",
    classes: "border-[var(--wf-success)]/30 bg-[var(--wf-success-bg)] text-[var(--wf-success)]",
    Icon: CheckCircle2,
  },
  active: {
    label: "Active",
    classes: "border-[var(--wf-success)]/30 bg-[var(--wf-success-bg)] text-[var(--wf-success)]",
    Icon: CheckCircle2,
  },
  failed: {
    label: "Failed",
    classes: "border-[var(--wf-error)]/30 bg-[var(--wf-error-bg)] text-[var(--wf-error)]",
    Icon: AlertCircle,
  },
  flagged: {
    label: "Flagged",
    classes: "border-[var(--wf-error)]/30 bg-[var(--wf-error-bg)] text-[var(--wf-error)]",
    Icon: AlertCircle,
  },
  pending: {
    label: "Pending",
    classes: "border-[var(--wf-warning)]/30 bg-[var(--wf-warning-bg)] text-[var(--wf-warning)]",
    Icon: Clock,
  },
  inactive: {
    label: "Inactive",
    classes:
      "border-[var(--wf-text-muted)]/30 bg-[var(--wf-surface-muted)] text-[var(--wf-text-muted)]",
    Icon: Clock,
  },
  refunded: {
    label: "Refunded",
    classes: "border-[var(--wf-info)]/30 bg-[var(--wf-info-bg)] text-[var(--wf-info)]",
    Icon: RotateCcw,
  },
};

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  const cfg = STATUS_STYLES[normalized] ?? {
    label: status,
    classes: "border-[var(--wf-border)] bg-[var(--wf-surface-muted)] text-[var(--wf-text)]",
    Icon: Clock,
  };
  const { Icon } = cfg;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[6px] border px-2 py-0.5 text-xs font-medium",
        cfg.classes
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
