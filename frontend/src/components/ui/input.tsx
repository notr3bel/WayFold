import * as React from "react";
import { cn } from "@/lib/utils";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, type = "text", ...props }, ref) => (
  <input
    ref={ref}
    type={type}
    className={cn(
      "flex h-9 w-full rounded-[8px] border border-[var(--wf-input-border)] bg-[var(--wf-input-bg)] px-3 py-1.5 text-sm text-[var(--wf-text)] placeholder:text-[var(--wf-text-muted)] focus-visible:border-[var(--wf-focus-ring)] focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-[var(--wf-focus-ring)]/25 disabled:cursor-not-allowed disabled:opacity-50",
      className
    )}
    {...props}
  />
));
Input.displayName = "Input";
