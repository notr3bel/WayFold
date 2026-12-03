"use client";

import { Check, Monitor, Moon, Sun } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import type { ThemeMode } from "@/lib/preferences";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/stores/ui-store";

const OPTIONS: Array<{ value: ThemeMode; label: string; Icon: typeof Sun }> = [
  { value: "light", label: "Light", Icon: Sun },
  { value: "dark", label: "Dark", Icon: Moon },
  { value: "system", label: "System", Icon: Monitor },
];

export function ThemeSwitcher() {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const theme = useUiStore((s) => s.preferences.theme);
  const resolvedTheme = useUiStore((s) => s.resolvedTheme);
  const setTheme = useUiStore((s) => s.setTheme);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    const onClickOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("mousedown", onClickOutside);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("mousedown", onClickOutside);
    };
  }, [open]);

  const ActiveIcon =
    theme === "system" ? Monitor : resolvedTheme === "dark" ? Moon : Sun;

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={`Appearance theme (${theme})`}
        aria-expanded={open}
        aria-haspopup="menu"
        title={`Theme: ${theme}`}
        className="flex h-9 w-9 items-center justify-center rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] text-[var(--wf-text)] transition-colors hover:bg-[var(--wf-hover)]"
      >
        <ActiveIcon className="h-4 w-4" aria-hidden="true" />
      </button>

      {open ? (
        <div
          role="menu"
          aria-label="Select appearance theme"
          className="absolute right-0 z-40 mt-2 w-40 rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface-elevated)] p-1.5 shadow-sm"
        >
          {OPTIONS.map((opt) => {
            const Icon = opt.Icon;
            const selected = theme === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                role="menuitemradio"
                aria-checked={selected}
                onClick={() => {
                  setTheme(opt.value);
                  setOpen(false);
                }}
                className={cn(
                  "flex w-full items-center justify-between rounded-[6px] px-2.5 py-2 text-xs font-medium transition-colors",
                  selected
                    ? "bg-[var(--wf-selected)] text-[var(--wf-primary)]"
                    : "text-[var(--wf-text)] hover:bg-[var(--wf-hover)]"
                )}
              >
                <span className="flex items-center gap-2">
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{opt.label}</span>
                </span>
                {selected ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : null}
              </button>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
