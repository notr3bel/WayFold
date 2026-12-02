import { AlertCircle, CheckCircle2, Clock, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";

const STATUS_STYLES: Record<
  string,
  { label: string; classes: string; Icon: typeof CheckCircle2 }
> = {
  succeeded: {
    label: "Succeeded",
    classes: "border-[#287451]/25 bg-[#287451]/10 text-[#287451]",
    Icon: CheckCircle2,
  },
  active: {
    label: "Active",
    classes: "border-[#287451]/25 bg-[#287451]/10 text-[#287451]",
    Icon: CheckCircle2,
  },
  failed: {
    label: "Failed",
    classes: "border-[#B63E3E]/25 bg-[#B63E3E]/10 text-[#B63E3E]",
    Icon: AlertCircle,
  },
  flagged: {
    label: "Flagged",
    classes: "border-[#B63E3E]/25 bg-[#B63E3E]/10 text-[#B63E3E]",
    Icon: AlertCircle,
  },
  pending: {
    label: "Pending",
    classes: "border-[#9A681C]/25 bg-[#9A681C]/10 text-[#9A681C]",
    Icon: Clock,
  },
  inactive: {
    label: "Inactive",
    classes: "border-[#65736F]/25 bg-[#65736F]/10 text-[#65736F]",
    Icon: Clock,
  },
  refunded: {
    label: "Refunded",
    classes: "border-[#326D91]/25 bg-[#326D91]/10 text-[#326D91]",
    Icon: RotateCcw,
  },
};

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  const cfg = STATUS_STYLES[normalized] ?? {
    label: status,
    classes: "border-[#DDE2DC] bg-[#F5F4EF] text-[#243337]",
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
