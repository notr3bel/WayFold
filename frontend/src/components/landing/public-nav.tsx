"use client";

import { ArrowRight, Menu, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { ThemeSwitcher } from "@/components/shared/theme-switcher";
import { WayfoldLogo } from "@/components/shared/wayfold-logo";
import { Button } from "@/components/ui/button";

const NAV_LINKS = [
  { label: "How It Works", href: "#how-it-works" },
  { label: "Engine", href: "#wayfold-engine" },
  { label: "Engineering Evidence", href: "#engineering-evidence" },
  { label: "Security", href: "#trust-architecture" },
];

export function PublicNav() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/95 backdrop-blur-sm">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <Link
          href="/"
          aria-label="Wayfold home"
          className="inline-flex items-center rounded-[6px] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--wf-focus-ring)]"
        >
          <WayfoldLogo />
        </Link>

        <nav aria-label="Public navigation" className="hidden items-center gap-6 md:flex">
          {NAV_LINKS.map((item) => (
            <a
              key={item.href}
              href={item.href}
              className="text-sm font-medium text-[var(--wf-text-secondary)] transition-colors hover:text-[var(--wf-primary)]"
            >
              {item.label}
            </a>
          ))}
        </nav>

        <div className="flex items-center gap-2.5">
          <ThemeSwitcher />

          <Link href="/overview" className="hidden sm:inline-flex">
            <Button size="sm" className="gap-1.5">
              <span>Launch Workspace</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </Link>

          <button
            type="button"
            className="inline-flex h-9 w-9 items-center justify-center rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] text-[var(--wf-text)] transition-colors hover:bg-[var(--wf-hover)] md:hidden"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-expanded={mobileOpen}
            aria-controls="public-mobile-nav"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
          >
            {mobileOpen ? (
              <X className="h-4 w-4" aria-hidden="true" />
            ) : (
              <Menu className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>
      </div>

      {mobileOpen ? (
        <div
          id="public-mobile-nav"
          className="border-t border-[var(--wf-border)] bg-[var(--wf-surface)] px-4 py-4 md:hidden"
        >
          <nav aria-label="Mobile public navigation" className="flex flex-col gap-1">
            {NAV_LINKS.map((item) => (
              <a
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-[8px] px-3 py-2 text-sm font-medium text-[var(--wf-text)] transition-colors hover:bg-[var(--wf-hover)]"
              >
                {item.label}
              </a>
            ))}
            <div className="mt-2 border-t border-[var(--wf-border)] pt-3">
              <Link
                href="/overview"
                onClick={() => setMobileOpen(false)}
                className="flex w-full items-center justify-center gap-2 rounded-[8px] bg-[var(--wf-primary)] px-4 py-2.5 text-sm font-medium text-[var(--wf-text-inverse)] transition-colors hover:bg-[var(--wf-primary-hover)]"
              >
                <span>Launch Workspace</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </nav>
        </div>
      ) : null}
    </header>
  );
}
