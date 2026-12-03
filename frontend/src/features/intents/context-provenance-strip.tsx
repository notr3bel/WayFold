"use client";

import { GitBranch, Link2 } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";
import type { ContextProvenanceItem, ProvenanceSource } from "@/types/intent";

const SOURCE_LABELS: Record<ProvenanceSource, string> = {
  explicit: "Explicitly requested",
  inherited: "Inherited from source workflow",
  default: "Application default",
};

const SOURCE_STYLES: Record<ProvenanceSource, string> = {
  explicit: "border-[var(--wf-primary)]/30 bg-[var(--wf-selected)] text-[var(--wf-primary)]",
  inherited: "border-[var(--wf-info)]/30 bg-[var(--wf-info-bg)] text-[var(--wf-info)]",
  default: "border-[var(--wf-border)] bg-[var(--wf-surface)] text-[var(--wf-text-muted)]",
};

export function ContextProvenanceStrip({
  sourceWorkflowId,
  sourceWorkflowObjective,
  provenance,
}: {
  sourceWorkflowId?: string | null;
  sourceWorkflowObjective?: string | null;
  provenance?: ContextProvenanceItem[];
}) {
  const items = provenance ?? [];
  if (!sourceWorkflowId && items.length === 0) return null;

  return (
    <div
      aria-label="Context provenance"
      className="flex flex-wrap items-center gap-2 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 px-3 py-2 text-xs"
    >
      {sourceWorkflowId ? (
        <Link
          href={`/workflows/${sourceWorkflowId}`}
          className="inline-flex items-center gap-1.5 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-2 py-0.5 text-[11px] font-medium text-[var(--wf-primary)] hover:bg-[var(--wf-hover)]"
        >
          <GitBranch className="h-3 w-3 shrink-0" aria-hidden="true" />
          <span>
            Source:{" "}
            {sourceWorkflowObjective
              ? sourceWorkflowObjective.slice(0, 60) +
                (sourceWorkflowObjective.length > 60 ? "…" : "")
              : sourceWorkflowId}
          </span>
        </Link>
      ) : null}

      {items.map((item) => (
        <div
          key={`${item.field}-${item.source}`}
          className="inline-flex flex-wrap items-center gap-1.5 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-2 py-0.5 text-[11px]"
        >
          <Link2 className="h-3 w-3 text-[var(--wf-text-muted)]" aria-hidden="true" />
          <span className="text-[var(--wf-text-muted)]">{item.label}:</span>
          <span className="font-mono font-medium text-[var(--wf-text)]">{item.value}</span>
          <span
            className={cn(
              "rounded-[4px] border px-1.5 py-0 text-[10px] font-medium",
              SOURCE_STYLES[item.source]
            )}
          >
            {SOURCE_LABELS[item.source]}
          </span>
        </div>
      ))}
    </div>
  );
}
