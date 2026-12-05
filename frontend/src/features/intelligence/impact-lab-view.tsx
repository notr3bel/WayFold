"use client";

import { BarChart3 } from "lucide-react";
import Link from "next/link";

import { ImpactLabTab } from "@/features/intelligence/impact-lab-tab";

export function ImpactLabView() {
  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <nav
          aria-label="Breadcrumb"
          className="flex items-center gap-1.5 text-xs text-[var(--wf-text-muted)]"
        >
          <Link href="/overview" className="hover:text-[var(--wf-text)]">
            Overview
          </Link>
          <span aria-hidden="true">/</span>
          <span className="font-medium text-[var(--wf-text)]">Impact Lab</span>
        </nav>

        <div className="flex flex-wrap items-center gap-2.5">
          <BarChart3 className="h-5 w-5 text-[var(--wf-primary)]" aria-hidden="true" />
          <h1 className="font-heading text-xl font-semibold tracking-tight text-[var(--wf-text)]">
            Impact Lab
          </h1>
        </div>
        <p className="max-w-3xl text-sm text-[var(--wf-text-secondary)]">
          Measure the operational impact of intent-native workflows through reproducible
          benchmarks, verified outcomes, and transparent engineering evidence.
        </p>
      </div>

      <ImpactLabTab />
    </div>
  );
}
