"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  BrainCircuit,
  Building2,
  ChevronDown,
  ChevronRight,
  Info,
  LogOut,
  Monitor,
  Moon,
  Palette,
  RotateCcw,
  Shield,
  Sun,
  User,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { ErrorState } from "@/components/shared/state-views";
import { WayfoldLogo } from "@/components/shared/wayfold-logo";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import type { DensityMode, MotionPreference, ThemeMode } from "@/lib/preferences";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { createClient } from "@/lib/supabase/client";
import { cn } from "@/lib/utils";
import { intentsApi } from "@/services/intents";
import { workspaceApi } from "@/services/workspace";
import { useUiStore } from "@/stores/ui-store";

type SettingsSectionId = "profile" | "appearance" | "intelligence" | "security" | "about";

const SECTIONS: Array<{ id: SettingsSectionId; label: string; Icon: typeof User }> = [
  { id: "profile", label: "Profile", Icon: User },
  { id: "appearance", label: "Appearance", Icon: Palette },
  { id: "intelligence", label: "Intelligence", Icon: BrainCircuit },
  { id: "security", label: "Security & Access", Icon: Shield },
  { id: "about", label: "About Wayfold", Icon: Info },
];

const ROLE_CAPABILITIES: Record<string, string[]> = {
  ADMIN: [
    "Read all organization business data",
    "Plan, approve, execute, and resume workflows",
    "Generate analytical reports and export CSV ledgers",
    "Inspect organization-wide Audit Trail records",
  ],
  OPERATOR: [
    "Read all organization business data",
    "Plan, approve, execute, and resume permitted workflows",
    "Generate analytical reports and export CSV ledgers",
  ],
  ANALYST: [
    "Read all organization business data",
    "Plan and execute analytical workflows",
    "Generate analytical reports and export CSV ledgers",
  ],
  VIEWER: [
    "Read-only access to permitted workspace resources",
    "Report generation, approvals, and CSV export are restricted",
  ],
};

export function SettingsView() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [activeSection, setActiveSection] = useState<SettingsSectionId>("profile");
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false);

  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: workspaceApi.getMe,
    staleTime: QUERY_STALE_TIMES.authMe,
  });

  const demoCapsQuery = useQuery({
    queryKey: ["demo-fault-capabilities"],
    queryFn: () => intentsApi.getDemoFaultCapabilities(),
    staleTime: QUERY_STALE_TIMES.staticCapabilities,
    retry: false,
  });

  const preferences = useUiStore((s) => s.preferences);
  const resolvedTheme = useUiStore((s) => s.resolvedTheme);
  const setTheme = useUiStore((s) => s.setTheme);
  const setDensity = useUiStore((s) => s.setDensity);
  const setReducedMotion = useUiStore((s) => s.setReducedMotion);
  const resetPreferences = useUiStore((s) => s.resetPreferences);

  async function handleSignOut() {
    const supabase = createClient();
    await supabase.auth.signOut();
    void queryClient.cancelQueries();
    queryClient.clear();
    router.push("/login");
    router.refresh();
  }

  if (meQuery.isError) {
    return (
      <ErrorState
        title="Unable to load account settings"
        message={meQuery.error.message}
        onRetry={() => meQuery.refetch()}
      />
    );
  }

  const user = meQuery.data;
  const capabilities = user ? ROLE_CAPABILITIES[user.role] ?? [] : [];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
          Settings
        </h1>
        <p className="mt-1 text-sm text-[var(--wf-text-muted)]">
          Manage appearance preferences and inspect verified account, intelligence, and security
          policies.
        </p>
      </div>

      {/* Responsive Section Navigation */}
      <div
        role="tablist"
        aria-label="Settings sections"
        className="flex flex-wrap gap-1.5 rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-1.5"
      >
        {SECTIONS.map((sec) => {
          const Icon = sec.Icon;
          const selected = activeSection === sec.id;
          return (
            <button
              key={sec.id}
              type="button"
              role="tab"
              id={`settings-tab-${sec.id}`}
              aria-selected={selected}
              aria-controls={`settings-panel-${sec.id}`}
              onClick={() => setActiveSection(sec.id)}
              className={cn(
                "inline-flex min-h-9 items-center gap-2 rounded-[7px] px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm",
                selected
                  ? "bg-[var(--wf-selected)] text-[var(--wf-primary)]"
                  : "text-[var(--wf-text-muted)] hover:bg-[var(--wf-hover)] hover:text-[var(--wf-text)]"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{sec.label}</span>
            </button>
          );
        })}
      </div>

      {/* Section A: Profile */}
      {activeSection === "profile" ? (
        <div
          role="tabpanel"
          id="settings-panel-profile"
          aria-labelledby="settings-tab-profile"
          className="space-y-5"
        >
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader className="flex flex-row items-center gap-2">
                <User className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
                <CardTitle>Authenticated Profile</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {meQuery.isLoading ? (
                  <Skeleton className="h-24 w-full" />
                ) : (
                  <>
                    <Row label="Full Name" value={user?.full_name ?? "Not specified"} />
                    <Row label="Email Address" value={user?.email ?? "—"} mono />
                    <Row label="Authentication" value="Supabase Auth (JWT)" />
                  </>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center gap-2">
                <Building2 className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
                <CardTitle>Organization Membership</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {meQuery.isLoading ? (
                  <Skeleton className="h-24 w-full" />
                ) : (
                  <>
                    <Row label="Organization" value={user?.organization.name ?? "—"} />
                    <Row label="Assigned Role" value={user?.role ?? "—"} mono />
                    <Row label="Workspace Mode" value="Read-only verified identity" />
                  </>
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="py-3">
              <button
                type="button"
                onClick={() => setShowTechnicalDetails((prev) => !prev)}
                aria-expanded={showTechnicalDetails}
                className="flex w-full items-center justify-between text-left"
              >
                <span className="font-heading text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                  Technical Identifiers
                </span>
                {showTechnicalDetails ? (
                  <ChevronDown className="h-4 w-4 text-[var(--wf-text-muted)]" />
                ) : (
                  <ChevronRight className="h-4 w-4 text-[var(--wf-text-muted)]" />
                )}
              </button>
            </CardHeader>
            {showTechnicalDetails ? (
              <CardContent className="space-y-3 pt-4 text-sm">
                <Row label="User ID" value={user?.user_id ?? "—"} mono />
                <Row label="Organization ID" value={user?.organization.id ?? "—"} mono />
                <Row label="Organization Slug" value={user?.organization.slug ?? "—"} mono />
              </CardContent>
            ) : null}
          </Card>
        </div>
      ) : null}

      {/* Section B: Appearance */}
      {activeSection === "appearance" ? (
        <div
          role="tabpanel"
          id="settings-panel-appearance"
          aria-labelledby="settings-tab-appearance"
          className="space-y-5"
        >
          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Palette className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
                <CardTitle>Theme Mode</CardTitle>
              </div>
              <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                Active: {resolvedTheme.toUpperCase()}
              </span>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <ThemePreviewCard
                  mode="light"
                  title="Light"
                  subtitle="Porcelain & Petrol"
                  selected={preferences.theme === "light"}
                  onSelect={setTheme}
                  Icon={Sun}
                  previewBg="#F5F4EF"
                  previewSurface="#FFFFFF"
                  previewAccent="#173E43"
                />
                <ThemePreviewCard
                  mode="dark"
                  title="Dark"
                  subtitle="Midnight Petrol"
                  selected={preferences.theme === "dark"}
                  onSelect={setTheme}
                  Icon={Moon}
                  previewBg="#111B1D"
                  previewSurface="#192729"
                  previewAccent="#82BDB5"
                />
                <ThemePreviewCard
                  mode="system"
                  title="System"
                  subtitle="Follow OS appearance"
                  selected={preferences.theme === "system"}
                  onSelect={setTheme}
                  Icon={Monitor}
                  previewBg="linear-gradient(135deg, #F5F4EF 50%, #111B1D 50%)"
                  previewSurface="#FFFFFF"
                  previewAccent="#39777D"
                />
              </div>

              <div className="grid grid-cols-1 gap-4 border-t border-[var(--wf-border)] pt-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    Interface Density (Tables & Cards)
                  </p>
                  <div className="flex gap-2">
                    {(["comfortable", "compact"] as DensityMode[]).map((mode) => (
                      <Button
                        key={mode}
                        type="button"
                        size="sm"
                        variant={preferences.density === mode ? "primary" : "secondary"}
                        aria-pressed={preferences.density === mode}
                        onClick={() => setDensity(mode)}
                        className="capitalize"
                      >
                        {mode}
                      </Button>
                    ))}
                  </div>
                  <p className="text-xs text-[var(--wf-text-muted)]">
                    Adjusts cell padding across operational tables and workspace cards.
                  </p>
                </div>

                <div className="space-y-2">
                  <p className="text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    Motion Preference
                  </p>
                  <div className="flex gap-2">
                    {(
                      [
                        { value: "system", label: "Respect OS Setting" },
                        { value: "reduce", label: "Reduce Motion" },
                      ] as Array<{ value: MotionPreference; label: string }>
                    ).map((opt) => (
                      <Button
                        key={opt.value}
                        type="button"
                        size="sm"
                        variant={preferences.reducedMotion === opt.value ? "primary" : "secondary"}
                        aria-pressed={preferences.reducedMotion === opt.value}
                        onClick={() => setReducedMotion(opt.value)}
                      >
                        {opt.label}
                      </Button>
                    ))}
                  </div>
                  <p className="text-xs text-[var(--wf-text-muted)]">
                    Operating system reduced-motion settings are always honored.
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--wf-border)] pt-4">
                <p className="text-xs text-[var(--wf-text-muted)]">
                  Appearance preferences are saved locally to this browser and device.
                </p>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={resetPreferences}
                  className="gap-1.5"
                >
                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  Reset Appearance Preferences
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Section C: Intelligence */}
      {activeSection === "intelligence" ? (
        <div
          role="tabpanel"
          id="settings-panel-intelligence"
          aria-labelledby="settings-tab-intelligence"
          className="space-y-5"
        >
          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <BrainCircuit className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
                <CardTitle>Intent & Execution Architecture</CardTitle>
              </div>
              <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[10px] uppercase text-[var(--wf-text-muted)]">
                Read-Only Policy
              </span>
            </CardHeader>
            <CardContent className="space-y-3 text-sm">
              <Row
                label="Intent Compilation"
                value="Structured schema compiler (Gemini / deterministic fallback)"
              />
              <Row
                label="Execution Model"
                value="Deterministic DAG planner with typed action handlers"
              />
              <Row
                label="Authorization Policy"
                value="Fail-closed per-action RBAC validated at plan, approval, and resume"
              />
              <Row
                label="Approval Gates"
                value="Mandatory human approval for mutating actions (e.g. report creation)"
              />
              <Row
                label="Outcome Verification"
                value="Post-execution schema, tenant, and monetary invariant checks"
              />
              <Row
                label="Failure Recovery"
                value="Bounded async retries, checkpointed resumption, and registered fallback"
              />
              <Row
                label="Demo Fault Injection (Live Status)"
                value={
                  demoCapsQuery.isLoading
                    ? "Checking..."
                    : demoCapsQuery.data?.enabled
                      ? "Enabled for authorized demo ADMIN"
                      : "Disabled"
                }
                mono
              />
              <p className="pt-2 text-xs text-[var(--wf-text-muted)]">
                Architecture descriptions reflect system design; mandatory authorization, approval,
                verification, and audit logging controls cannot be disabled from settings.
              </p>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Section D: Security & Access */}
      {activeSection === "security" ? (
        <div
          role="tabpanel"
          id="settings-panel-security"
          aria-labelledby="settings-tab-security"
          className="space-y-5"
        >
          <Card>
            <CardHeader className="flex flex-row items-center gap-2">
              <Shield className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
              <CardTitle>Security & Access Summary</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="space-y-3">
                <Row label="Authenticated Account" value={user?.email ?? "—"} mono />
                <Row label="Organization" value={user?.organization.name ?? "—"} />
                <Row label="Authoritative Role" value={user?.role ?? "—"} mono />
                <Row
                  label="Data Isolation"
                  value="PostgreSQL Row-Level Security (wayfold_runtime) scoped per organization"
                />
                <Row
                  label="Sensitive Actions"
                  value="SHA-256 plan digest verification and explicit approval gates"
                />
              </div>

              <div className="border-t border-[var(--wf-border)] pt-4">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                  Effective Role Permissions
                </p>
                <ul className="list-disc space-y-1.5 pl-5 text-sm text-[var(--wf-text)]">
                  {capabilities.map((cap) => (
                    <li key={cap}>{cap}</li>
                  ))}
                </ul>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--wf-border)] pt-4">
                <Link href="/audit-trail">
                  <Button type="button" variant="secondary" size="sm" className="gap-1.5">
                    Inspect Audit Trail
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={handleSignOut}
                  className="gap-1.5"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                  Sign out
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {/* Section E: About Wayfold */}
      {activeSection === "about" ? (
        <div
          role="tabpanel"
          id="settings-panel-about"
          aria-labelledby="settings-tab-about"
          className="space-y-5"
        >
          <Card>
            <CardHeader>
              <WayfoldLogo />
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <p className="text-[var(--wf-text)]">
                Wayfold is an intent-native web application that transforms human objectives into
                secure, executable application workflows and dynamically composes interfaces around
                verified business outcomes.
              </p>

              <div className="space-y-3 border-t border-[var(--wf-border)] pt-4">
                <Row label="Tagline" value="A shorter way to everything." />
                <Row label="Event & Track" value="SpectoV SNH'26 — Web Development Track" />
                <Row label="Problem Statement" value="WebIntentOS — Intent-Based Web Navigation" />
                <Row
                  label="Dataset Disclosure"
                  value="Meridian Commerce uses synthetic demonstration data (customers, products, transactions)"
                />
                <Row
                  label="Core Stack"
                  value="Next.js App Router, TypeScript, Tailwind CSS, FastAPI, PostgreSQL, Supabase Auth"
                />
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}

function ThemePreviewCard({
  mode,
  title,
  subtitle,
  selected,
  onSelect,
  Icon,
  previewBg,
  previewSurface,
  previewAccent,
}: {
  mode: ThemeMode;
  title: string;
  subtitle: string;
  selected: boolean;
  onSelect: (mode: ThemeMode) => void;
  Icon: typeof Sun;
  previewBg: string;
  previewSurface: string;
  previewAccent: string;
}) {
  return (
    <button
      type="button"
      onClick={() => onSelect(mode)}
      aria-pressed={selected}
      className={cn(
        "flex flex-col gap-2.5 rounded-[8px] border p-3 text-left transition-colors",
        selected
          ? "border-[var(--wf-primary)] bg-[var(--wf-selected)]"
          : "border-[var(--wf-border)] bg-[var(--wf-bg)] hover:bg-[var(--wf-hover)]"
      )}
    >
      <div
        className="flex h-14 w-full items-end rounded-[6px] border border-[var(--wf-border)] p-2"
        style={{ background: previewBg }}
        aria-hidden="true"
      >
        <div
          className="flex h-6 w-full items-center justify-between rounded-[4px] px-2"
          style={{ backgroundColor: previewSurface }}
        >
          <span className="h-2 w-10 rounded-full" style={{ backgroundColor: previewAccent }} />
          <span
            className="h-2 w-4 rounded-full opacity-60"
            style={{ backgroundColor: previewAccent }}
          />
        </div>
      </div>
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold text-[var(--wf-text)]">{title}</p>
          <p className="text-[11px] text-[var(--wf-text-muted)]">{subtitle}</p>
        </div>
        <Icon className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
      </div>
    </button>
  );
}

function Row({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--wf-border)] pb-2 last:border-b-0 last:pb-0">
      <span className="text-xs font-medium text-[var(--wf-text-muted)]">{label}</span>
      <span className={mono ? "font-mono text-xs text-[var(--wf-text)]" : "text-sm text-[var(--wf-text)]"}>
        {value}
      </span>
    </div>
  );
}
