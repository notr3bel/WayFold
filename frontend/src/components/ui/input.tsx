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
      "flex h-9 w-full rounded-[8px] border border-[#DDE2DC] bg-white px-3 py-1.5 text-sm text-[#243337] placeholder:text-[#65736F] focus-visible:border-[#173E43] focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-[#173E43]/25 disabled:cursor-not-allowed disabled:opacity-50",
      className
    )}
    {...props}
  />
));
Input.displayName = "Input";
