import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-[8px] text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--wf-focus-ring)]",
  {
    variants: {
      variant: {
        primary:
          "bg-[var(--wf-primary)] text-[var(--wf-text-inverse)] hover:bg-[var(--wf-primary-hover)]",
        secondary:
          "border border-[var(--wf-border)] bg-[var(--wf-surface)] text-[var(--wf-text)] hover:bg-[var(--wf-hover)]",
        ghost: "text-[var(--wf-text)] hover:bg-[var(--wf-selected)]",
        accent:
          "bg-[var(--wf-accent)] text-[var(--wf-text-inverse)] hover:bg-[var(--wf-accent-hover)]",
        danger: "bg-[var(--wf-error)] text-[var(--wf-text-inverse)] hover:opacity-90",
      },
      size: {
        sm: "h-8 px-3 text-xs",
        md: "h-9 px-4 text-sm",
        lg: "h-10 px-5 text-sm",
        icon: "h-9 w-9",
      },
    },
    defaultVariants: {
      variant: "primary",
      size: "md",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button
      ref={ref}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  )
);
Button.displayName = "Button";
