"use client";

import * as React from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

interface DialogProps {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  className?: string;
}

export function Dialog({
  open,
  onClose,
  title,
  subtitle,
  children,
  className,
}: DialogProps) {
  React.useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[var(--wf-overlay)] p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="wayfold-dialog-title"
      onClick={onClose}
    >
      <div
        className={cn(
          "max-h-[88vh] w-full max-w-2xl overflow-y-auto rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)] text-[var(--wf-text)] shadow-sm",
          className
        )}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-[var(--wf-border)] bg-[var(--wf-surface)] px-5 py-4">
          <div>
            <h2
              id="wayfold-dialog-title"
              className="font-heading text-base font-semibold text-[var(--wf-text)]"
            >
              {title}
            </h2>
            {subtitle ? (
              <p className="mt-0.5 font-mono text-xs text-[var(--wf-text-muted)]">{subtitle}</p>
            ) : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="rounded-[6px] p-1.5 text-[var(--wf-text-muted)] hover:bg-[var(--wf-hover)] hover:text-[var(--wf-text)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}
