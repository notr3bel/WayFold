import {
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  GitBranch,
  Lock,
  ShieldCheck,
} from "lucide-react";
import Image from "next/image";
import Link from "next/link";

import { FoldVisualization } from "@/components/landing/fold-visualization";
import { PublicNav } from "@/components/landing/public-nav";
import { WayfoldLogo } from "@/components/shared/wayfold-logo";
import {
  BENCHMARK_SUMMARY,
  CONTROLLED_BENCHMARK_COMPARISONS,
  ENGINEERING_EVIDENCE_METRICS,
  FOLD_PROJECT_META,
  TRUST_MECHANISMS,
  WAYFOLD_ENGINE_STAGES,
} from "@/lib/fold-metadata";

const TRADITIONAL_STEPS = [
  "Find the correct application page",
  "Configure filters",
  "Inspect records",
  "Correlate information",
  "Construct the desired output",
];

const WAYFOLD_STEPS = [
  "Express an objective",
  "Review the generated workflow",
  "Execute permitted actions",
  "Receive a verified, adaptive workspace",
];

export function LandingPage() {
  return (
    <div className="min-h-screen bg-[var(--wf-bg)] text-[var(--wf-text)]">
      {/* SECTION A — PUBLIC NAVIGATION */}
      <PublicNav />

      <main id="main-content">
        {/* SECTION B — SIGNATURE HERO */}
        <section className="wf-editorial-grid border-b border-[var(--wf-border)]">
          <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10 lg:px-8 lg:py-11">
            <div className="max-w-3xl">
              <p className="inline-flex items-center gap-2 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 py-1 font-mono text-[11px] font-medium tracking-wider text-[var(--wf-primary)]">
                <span className="h-1.5 w-1.5 rounded-full bg-[var(--wf-accent)]" aria-hidden="true" />
                SNH26 · Web Development · SNH-WD-05
              </p>

              <h1 className="mt-4 font-heading text-4xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-5xl lg:text-[52px] lg:leading-[1.08]">
                A shorter way to everything.
              </h1>

              <p className="mt-3 font-heading text-xl font-semibold text-[var(--wf-text)] sm:text-2xl">
                Express your goal. Let the web find the way.
              </p>

              <p className="mt-3 max-w-2xl text-base leading-relaxed text-[var(--wf-text-secondary)]">
                Wayfold transforms human objectives into secure, executable application workflows.
                Instead of navigating menus, pages and controls, express what you want to
                accomplish and let Wayfold construct the execution path.
              </p>

              <div className="mt-6 flex flex-wrap items-center gap-3.5">
                <Link
                  href="/overview"
                  className="inline-flex items-center gap-2 rounded-[8px] bg-[var(--wf-primary)] px-5 py-2.5 text-sm font-semibold text-[var(--wf-text-inverse)] transition-colors hover:bg-[var(--wf-primary-hover)]"
                >
                  <span>Experience Wayfold</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>

                <a
                  href="#wayfold-engine"
                  className="inline-flex items-center gap-2 rounded-[8px] border border-[var(--wf-border-strong)] bg-[var(--wf-surface)] px-5 py-2.5 text-sm font-semibold text-[var(--wf-text)] transition-colors hover:bg-[var(--wf-hover)]"
                >
                  <span>Discover the Engine</span>
                </a>
              </div>
            </div>

            {/* SECTION C — SIGNATURE FOLD VISUALIZATION */}
            <div className="mt-8 sm:mt-9">
              <FoldVisualization />
            </div>
          </div>
        </section>

        {/* SECTION D — ENGINEERING EVIDENCE STRIP */}
        <section
          id="engineering-evidence"
          aria-labelledby="evidence-strip-heading"
          className="border-b border-[var(--wf-border)] bg-[var(--wf-surface)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8">
            <div className="mb-6 flex flex-wrap items-baseline justify-between gap-2">
              <h2
                id="evidence-strip-heading"
                className="font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-text-muted)]"
              >
                Verified Engineering &amp; Benchmark Evidence
              </h2>
              <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                Static repository evidence · No live tenant telemetry exposed
              </span>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {ENGINEERING_EVIDENCE_METRICS.map((metric) => (
                <div
                  key={metric.id}
                  className="rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-5"
                >
                  <p className="font-heading text-3xl font-bold tracking-tight text-[var(--wf-primary)]">
                    {metric.value}
                  </p>
                  <p className="mt-1.5 text-sm font-semibold text-[var(--wf-text)]">
                    {metric.label}
                  </p>
                  <p className="mt-2 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    {metric.detail}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* SECTION E — THE PROBLEM */}
        <section
          id="how-it-works"
          aria-labelledby="the-problem-heading"
          className="border-b border-[var(--wf-border)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div className="max-w-2xl">
                <p className="font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-primary)]">
                  Conceptual Interaction Comparison
                </p>
                <h2
                  id="the-problem-heading"
                  className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-3xl"
                >
                  Changing the interaction model, not adding a chat sidebar.
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-[var(--wf-text-secondary)]">
                  Enterprise software forces operators to translate their goal into manual clicks
                  across disconnected views. Wayfold compiles the objective directly into an
                  inspectable, policy-checked execution path.
                </p>
              </div>
              <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 py-1 font-mono text-[11px] text-[var(--wf-text-muted)]">
                Illustrative model · Not measured benchmark counts
              </span>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-2">
              {/* Traditional Navigation */}
              <div className="rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-6">
                <div className="flex items-center justify-between border-b border-[var(--wf-border)] pb-3">
                  <h3 className="font-heading text-base font-semibold text-[var(--wf-text)]">
                    Traditional Navigation
                  </h3>
                  <span className="font-mono text-xs text-[var(--wf-text-muted)]">
                    Page-by-Page Traversal
                  </span>
                </div>
                <ol className="mt-5 space-y-3">
                  {TRADITIONAL_STEPS.map((step, index) => (
                    <li key={step} className="flex items-start gap-3">
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] font-mono text-xs text-[var(--wf-text-muted)]">
                        {index + 1}
                      </span>
                      <span className="pt-0.5 text-sm text-[var(--wf-text-secondary)]">
                        {step}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>

              {/* Wayfold */}
              <div className="rounded-[10px] border border-[var(--wf-primary)]/40 bg-[var(--wf-surface)] p-6">
                <div className="flex items-center justify-between border-b border-[var(--wf-border)] pb-3">
                  <h3 className="font-heading text-base font-semibold text-[var(--wf-primary)]">
                    Wayfold (Intent-Native)
                  </h3>
                  <span className="rounded-[6px] bg-[var(--wf-selected)] px-2 py-0.5 font-mono text-xs font-medium text-[var(--wf-primary)]">
                    Folded Execution Path
                  </span>
                </div>
                <ol className="mt-5 space-y-3">
                  {WAYFOLD_STEPS.map((step, index) => (
                    <li key={step} className="flex items-start gap-3">
                      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-[6px] bg-[var(--wf-primary)] font-mono text-xs font-semibold text-[var(--wf-text-inverse)]">
                        {index + 1}
                      </span>
                      <span className="pt-0.5 text-sm font-medium text-[var(--wf-text)]">
                        {step}
                      </span>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION F — THE WAYFOLD ENGINE */}
        <section
          id="wayfold-engine"
          aria-labelledby="engine-pipeline-heading"
          className="border-b border-[var(--wf-border)] bg-[var(--wf-surface)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="max-w-3xl">
              <p className="font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-primary)]">
                Deterministic Architecture
              </p>
              <h2
                id="engine-pipeline-heading"
                className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-3xl"
              >
                The Wayfold Engine
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[var(--wf-text-secondary)]">
                Wayfold separates AI-assisted interpretation from deterministic execution.
                Gemini compiles structured intent JSON only; it never executes database queries
                or unrestricted application actions.
              </p>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4">
              {WAYFOLD_ENGINE_STAGES.map((stage) => (
                <article
                  key={stage.step}
                  className="flex flex-col justify-between rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-5"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-semibold text-[var(--wf-primary)]">
                        STAGE {stage.step}
                      </span>
                      <GitBranch className="h-3.5 w-3.5 text-[var(--wf-text-muted)]" aria-hidden="true" />
                    </div>
                    <h3 className="mt-2 font-heading text-base font-bold text-[var(--wf-primary)]">
                      {stage.name}
                    </h3>
                    <p className="mt-1 text-xs font-semibold text-[var(--wf-text)]">
                      {stage.summary}
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                      {stage.detail}
                    </p>
                  </div>
                </article>
              ))}

              {/* Separation of Concerns Callout Card */}
              <div className="flex flex-col justify-between rounded-[10px] border border-[var(--wf-primary)]/30 bg-[var(--wf-surface-muted)] p-5">
                <div>
                  <span className="font-mono text-xs font-semibold text-[var(--wf-primary)]">
                    EXECUTION BOUNDARY
                  </span>
                  <h3 className="mt-2 font-heading text-base font-bold text-[var(--wf-primary)]">
                    Strict AI / Execution Separation
                  </h3>
                  <p className="mt-2 text-xs leading-relaxed text-[var(--wf-text)]">
                    Plans are bound by SHA-256 digests and TTLs, evaluated against backend RBAC,
                    and executed solely through 17 allowlisted Python handlers.
                  </p>
                </div>
                <p className="mt-4 font-mono text-[11px] text-[var(--wf-text-secondary)]">
                  Compile (AI) ≠ Execute (Deterministic)
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION G — ONE ENGINE, DIFFERENT OUTCOMES */}
        <section
          aria-labelledby="outcomes-heading"
          className="border-b border-[var(--wf-border)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="max-w-3xl">
              <p className="font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-primary)]">
                Adaptive Workspace Composition
              </p>
              <h2
                id="outcomes-heading"
                className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-3xl"
              >
                One engine, different outcomes.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[var(--wf-text-secondary)]">
                The same intent-to-DAG pipeline composes goal-specific workspaces from 24
                allowlisted component types backed by 14 React renderer components — matching the
                interface to the operational task.
              </p>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-3">
              {/* Outcome 1: Real Screenshot */}
              <article className="flex flex-col overflow-hidden rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)]">
                <div className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--wf-primary)]">
                      Production Capture
                    </span>
                    <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                      Failure Investigation
                    </span>
                  </div>
                  <div className="overflow-hidden rounded-[6px] border border-[var(--wf-border)]">
                    <Image
                      src="/screenshots/workspace-failure-investigation.png"
                      alt="Adaptive workspace showing failed transaction findings, impacted customers, and failure reason distribution"
                      width={1440}
                      height={900}
                      className="h-auto w-full object-cover"
                    />
                  </div>
                </div>
                <div className="flex flex-1 flex-col p-5">
                  <h3 className="font-heading text-base font-bold text-[var(--wf-primary)]">
                    Investigate operational failures
                  </h3>
                  <p className="mt-2 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-3 py-2 font-mono text-xs text-[var(--wf-text)]">
                    &ldquo;Investigate failed transactions over the last seven days and identify
                    affected customers.&rdquo;
                  </p>
                  <p className="mt-3 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    Composes failure findings, affected customer counts, failure reason breakdown,
                    and gateway telemetry in one verified view.
                  </p>
                </div>
              </article>

              {/* Outcome 2: Real Screenshot */}
              <article className="flex flex-col overflow-hidden rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)]">
                <div className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--wf-primary)]">
                      Production Capture
                    </span>
                    <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                      Comparative Analysis
                    </span>
                  </div>
                  <div className="overflow-hidden rounded-[6px] border border-[var(--wf-border)]">
                    <Image
                      src="/screenshots/workspace-product-comparison.png"
                      alt="Adaptive workspace comparing top three products by revenue with a bar chart and comparative metrics table"
                      width={1440}
                      height={900}
                      className="h-auto w-full object-cover"
                    />
                  </div>
                </div>
                <div className="flex flex-1 flex-col p-5">
                  <h3 className="font-heading text-base font-bold text-[var(--wf-primary)]">
                    Compare business performance
                  </h3>
                  <p className="mt-2 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-3 py-2 font-mono text-xs text-[var(--wf-text)]">
                    &ldquo;Compare the top three products by revenue over the last 30 days.&rdquo;
                  </p>
                  <p className="mt-3 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    Renders ranked product cards, a revenue comparison bar chart, and unit/share
                    metrics without manual report building.
                  </p>
                </div>
              </article>

              {/* Outcome 3: Explicitly Labeled Illustrative Schematic */}
              <article className="flex flex-col overflow-hidden rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)]">
                <div className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--wf-primary)]">
                      Illustrative Schematic Preview
                    </span>
                    <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                      Approval-Gated
                    </span>
                  </div>
                  <div
                    aria-label="Illustrative schematic preview of an approval-controlled revenue report workflow"
                    className="flex aspect-[16/10] flex-col justify-between rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-4"
                  >
                    <div className="flex items-center justify-between border-b border-[var(--wf-border)] pb-2">
                      <span className="font-mono text-[11px] font-semibold text-[var(--wf-primary)]">
                        REVENUE REPORT · MUTATION GATE
                      </span>
                      <span className="rounded-[4px] bg-[var(--wf-warning-bg)] px-2 py-0.5 font-mono text-[10px] font-semibold text-[var(--wf-warning)]">
                        AWAITING APPROVAL
                      </span>
                    </div>
                    <div className="grid grid-cols-3 gap-2 py-2">
                      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-2">
                        <span className="block font-mono text-[9px] text-[var(--wf-text-muted)]">
                          STEP 1
                        </span>
                        <span className="mt-0.5 block text-[11px] font-semibold text-[var(--wf-text)]">
                          Digest Bound
                        </span>
                      </div>
                      <div className="rounded-[6px] border border-[var(--wf-accent)]/50 bg-[var(--wf-bg)] p-2">
                        <span className="block font-mono text-[9px] font-semibold text-[var(--wf-primary)]">
                          STEP 2
                        </span>
                        <span className="mt-0.5 block text-[11px] font-semibold text-[var(--wf-text)]">
                          ADMIN Approve
                        </span>
                      </div>
                      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-2">
                        <span className="block font-mono text-[9px] text-[var(--wf-success)]">
                          STEP 3
                        </span>
                        <span className="mt-0.5 block text-[11px] font-semibold text-[var(--wf-text)]">
                          CSV Export
                        </span>
                      </div>
                    </div>
                    <div className="flex items-center justify-between border-t border-[var(--wf-border)] pt-2 font-mono text-[10px] text-[var(--wf-text-muted)]">
                      <span>Idempotency key enforced</span>
                      <span>Audit logged</span>
                    </div>
                  </div>
                </div>
                <div className="flex flex-1 flex-col p-5">
                  <h3 className="font-heading text-base font-bold text-[var(--wf-primary)]">
                    Generate an approval-controlled report
                  </h3>
                  <p className="mt-2 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-3 py-2 font-mono text-xs text-[var(--wf-text)]">
                    &ldquo;Generate a revenue report for the previous calendar month.&rdquo;
                  </p>
                  <p className="mt-3 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    Pauses non-read-only execution for explicit ADMIN approval before persisting
                    the report snapshot and formula-sanitized CSV export.
                  </p>
                </div>
              </article>
            </div>
          </div>
        </section>

        {/* SECTION H — TRUST BY ARCHITECTURE */}
        <section
          id="trust-architecture"
          aria-labelledby="trust-heading"
          className="border-b border-[var(--wf-border)] bg-[var(--wf-surface)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="max-w-3xl">
              <p className="font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-primary)]">
                Defense-in-Depth Controls
              </p>
              <h2
                id="trust-heading"
                className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-3xl"
              >
                Trust by architecture.
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-[var(--wf-text-secondary)]">
                Every workflow runs inside explicit authentication, authorization, database
                isolation, and recovery boundaries implemented in the platform codebase.
              </p>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
              {TRUST_MECHANISMS.map((item) => (
                <div
                  key={item.title}
                  className="rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-4"
                >
                  <ShieldCheck
                    className="h-4 w-4 text-[var(--wf-primary)]"
                    aria-hidden="true"
                  />
                  <h3 className="mt-2.5 font-heading text-sm font-bold text-[var(--wf-text)]">
                    {item.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* SECTION I — REPRODUCIBLE IMPACT */}
        <section
          aria-labelledby="reproducible-impact-heading"
          className="border-b border-[var(--wf-border)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div className="max-w-2xl">
                <p className="font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-primary)]">
                  Controlled Synthetic Benchmarks
                </p>
                <h2
                  id="reproducible-impact-heading"
                  className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-3xl"
                >
                  Reproducible Impact
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-[var(--wf-text-secondary)]">
                  Measured discrete UI interaction counts across three comparable controlled
                  synthetic benchmark scenarios ({BENCHMARK_SUMMARY.executionMode}), not
                  production user-study results.
                </p>
              </div>

              <div className="flex flex-wrap gap-3">
                <a
                  href={FOLD_PROJECT_META.benchmarkEvidenceUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-[8px] border border-[var(--wf-border-strong)] bg-[var(--wf-surface)] px-3.5 py-2 text-xs font-semibold text-[var(--wf-primary)] transition-colors hover:bg-[var(--wf-hover)]"
                >
                  <span>Benchmark Evidence JSON</span>
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
                <a
                  href={FOLD_PROJECT_META.githubUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-[8px] border border-[var(--wf-border-strong)] bg-[var(--wf-surface)] px-3.5 py-2 text-xs font-semibold text-[var(--wf-text)] transition-colors hover:bg-[var(--wf-hover)]"
                >
                  <span>Engineering Documentation</span>
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              </div>
            </div>

            <div className="mt-8 grid grid-cols-1 gap-4 md:grid-cols-3">
              {CONTROLLED_BENCHMARK_COMPARISONS.map((row) => (
                <div
                  key={row.id}
                  className="rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-5"
                >
                  <div className="flex items-baseline justify-between gap-2">
                    <h3 className="font-heading text-base font-bold text-[var(--wf-text)]">
                      {row.scenario}
                    </h3>
                    <span className="rounded-[6px] bg-[var(--wf-success-bg)] px-2 py-0.5 font-mono text-xs font-semibold text-[var(--wf-success)]">
                      -{row.reductionPct}
                    </span>
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-3 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                    <div>
                      <p className="font-mono text-[10px] uppercase text-[var(--wf-text-muted)]">
                        Manual
                      </p>
                      <p className="mt-0.5 font-heading text-xl font-bold text-[var(--wf-text-secondary)]">
                        {row.manualInteractions}
                      </p>
                    </div>
                    <div>
                      <p className="font-mono text-[10px] uppercase text-[var(--wf-primary)]">
                        Intent-Native
                      </p>
                      <p className="mt-0.5 font-heading text-xl font-bold text-[var(--wf-primary)]">
                        {row.intentInteractions}
                      </p>
                    </div>
                  </div>

                  <p className="mt-3 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    {row.note}
                  </p>
                </div>
              ))}
            </div>

            <div className="mt-6 grid grid-cols-1 gap-4 rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-5 sm:grid-cols-3">
              <div className="flex items-center gap-3">
                <CheckCircle2 className="h-5 w-5 shrink-0 text-[var(--wf-success)]" aria-hidden="true" />
                <div>
                  <p className="font-mono text-xs text-[var(--wf-text-muted)]">
                    Mean interaction reduction
                  </p>
                  <p className="font-heading text-lg font-bold text-[var(--wf-primary)]">
                    {BENCHMARK_SUMMARY.meanReductionPct}
                  </p>
                </div>
              </div>
              <div>
                <p className="font-mono text-xs text-[var(--wf-text-muted)]">
                  Aggregate interactions
                </p>
                <p className="font-heading text-lg font-bold text-[var(--wf-primary)]">
                  {BENCHMARK_SUMMARY.aggregateManual} to {BENCHMARK_SUMMARY.aggregateIntent}
                </p>
              </div>
              <div>
                <p className="font-mono text-xs text-[var(--wf-text-muted)]">
                  Comparable outcomes matched
                </p>
                <p className="font-heading text-lg font-bold text-[var(--wf-primary)]">
                  {BENCHMARK_SUMMARY.comparableMatched}
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION J — EVALUATOR ENTRY */}
        <section
          aria-labelledby="evaluator-entry-heading"
          className="border-b border-[var(--wf-border)] bg-[var(--wf-surface)]"
        >
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
            <div className="rounded-[12px] border border-[var(--wf-primary)]/25 bg-[var(--wf-bg)] p-6 sm:p-10">
              <div className="max-w-2xl">
                <p className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold uppercase tracking-[0.12em] text-[var(--wf-primary)]">
                  <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                  Authenticated Workspace Entry
                </p>
                <h2
                  id="evaluator-entry-heading"
                  className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-primary)] sm:text-3xl"
                >
                  Your objective. Your execution path.
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-[var(--wf-text-secondary)]">
                  The Wayfold workspace operates in an authenticated synthetic demonstration
                  environment with server-enforced organization RBAC. Public registration is
                  disabled; evaluators sign in using their assigned credentials.
                </p>
                <p className="mt-2 text-xs text-[var(--wf-text-muted)]">
                  Note: The hosted free-tier backend may take additional time to initialize after
                  periods of inactivity.
                </p>

                <div className="mt-7 flex flex-wrap items-center gap-3.5">
                  <Link
                    href="/overview"
                    className="inline-flex items-center gap-2 rounded-[8px] bg-[var(--wf-primary)] px-5 py-3 text-sm font-semibold text-[var(--wf-text-inverse)] transition-colors hover:bg-[var(--wf-primary-hover)]"
                  >
                    <span>Launch Workspace</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>

                  <a
                    href={FOLD_PROJECT_META.githubUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 rounded-[8px] border border-[var(--wf-border-strong)] bg-[var(--wf-surface)] px-5 py-3 text-sm font-semibold text-[var(--wf-text)] transition-colors hover:bg-[var(--wf-hover)]"
                  >
                    <span>View Source Code</span>
                    <ExternalLink className="h-4 w-4" aria-hidden="true" />
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* SECTION K — FOOTER */}
      <footer className="bg-[var(--wf-bg)]">
        <div className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-10 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
          <div className="space-y-2">
            <WayfoldLogo />
            <p className="text-sm font-medium text-[var(--wf-text)]">
              A shorter way to everything.
            </p>
            <p className="font-mono text-xs text-[var(--wf-text-muted)]">
              SpectoV SNH26 · Project ID: SNH-WD-05 · Web Development
            </p>
          </div>

          <div className="flex flex-col gap-3 lg:items-end">
            <div className="flex flex-wrap items-center gap-5 text-sm font-medium">
              <Link
                href="/overview"
                className="text-[var(--wf-primary)] hover:underline"
              >
                Workspace Entry
              </Link>
              <a
                href={FOLD_PROJECT_META.githubUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-[var(--wf-text-secondary)] hover:text-[var(--wf-primary)]"
              >
                <span>GitHub Repository</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </div>
            <p className="max-w-md text-xs text-[var(--wf-text-muted)] lg:text-right">
              All operational telemetry and benchmark fixtures shown in Wayfold use synthetic
              demonstration data.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
