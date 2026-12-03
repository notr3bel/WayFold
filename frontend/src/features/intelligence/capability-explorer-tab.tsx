"use client";

import { Lock, Search, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";

import { EmptyState } from "@/components/shared/state-views";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { StudioCapabilityDomain, StudioCapabilityItem } from "@/types/intent";

const DOMAIN_ORDER: StudioCapabilityDomain[] = [
  "Transactions",
  "Customers",
  "Products",
  "Revenue analytics",
  "Reports",
  "Workspace composition",
];

type AvailabilityFilter = "all" | "available" | "restricted";
type OperationFilter = "all" | "read_only" | "mutation";

export function CapabilityExplorerTab({
  capabilities,
  effectiveRole,
}: {
  capabilities: StudioCapabilityItem[];
  effectiveRole: string;
}) {
  const [search, setSearch] = useState("");
  const [domainFilter, setDomainFilter] = useState<"all" | StudioCapabilityDomain>("all");
  const [availabilityFilter, setAvailabilityFilter] = useState<AvailabilityFilter>("all");
  const [operationFilter, setOperationFilter] = useState<OperationFilter>("all");

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return capabilities.filter((cap) => {
      if (domainFilter !== "all" && cap.domain !== domainFilter) return false;
      if (availabilityFilter === "available" && !cap.available_for_current_role) return false;
      if (availabilityFilter === "restricted" && cap.available_for_current_role) return false;
      if (operationFilter === "read_only" && !cap.is_read_only) return false;
      if (operationFilter === "mutation" && cap.is_read_only) return false;
      if (!q) return true;
      return (
        cap.name.toLowerCase().includes(q) ||
        cap.action_id.toLowerCase().includes(q) ||
        cap.description.toLowerCase().includes(q) ||
        cap.domain.toLowerCase().includes(q)
      );
    });
  }, [capabilities, search, domainFilter, availabilityFilter, operationFilter]);

  const grouped = useMemo(() => {
    const map = new Map<StudioCapabilityDomain, StudioCapabilityItem[]>();
    for (const domain of DOMAIN_ORDER) {
      map.set(domain, []);
    }
    for (const cap of filtered) {
      const list = map.get(cap.domain);
      if (list) list.push(cap);
    }
    return DOMAIN_ORDER.map((domain) => ({
      domain,
      items: map.get(domain) ?? [],
    })).filter((g) => g.items.length > 0);
  }, [filtered]);

  return (
    <div className="space-y-5">
      <Card>
        <CardContent className="space-y-3 p-4">
          <div className="flex flex-col gap-3 md:flex-row md:items-center">
            <div className="relative flex-1">
              <Search
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--wf-text-muted)]"
                aria-hidden="true"
              />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search capabilities by name, action_id, or description..."
                aria-label="Search capabilities"
                className="pl-9"
              />
            </div>

            <div className="flex flex-wrap gap-2">
              <select
                aria-label="Filter by domain"
                value={domainFilter}
                onChange={(e) =>
                  setDomainFilter(e.target.value as "all" | StudioCapabilityDomain)
                }
                className="h-9 rounded-[8px] border border-[var(--wf-input-border)] bg-[var(--wf-input-bg)] px-2.5 text-xs text-[var(--wf-text)]"
              >
                <option value="all">All Domains</option>
                {DOMAIN_ORDER.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by availability"
                value={availabilityFilter}
                onChange={(e) => setAvailabilityFilter(e.target.value as AvailabilityFilter)}
                className="h-9 rounded-[8px] border border-[var(--wf-input-border)] bg-[var(--wf-input-bg)] px-2.5 text-xs text-[var(--wf-text)]"
              >
                <option value="all">All Availability ({effectiveRole})</option>
                <option value="available">Available to {effectiveRole}</option>
                <option value="restricted">Restricted for {effectiveRole}</option>
              </select>

              <select
                aria-label="Filter by operation type"
                value={operationFilter}
                onChange={(e) => setOperationFilter(e.target.value as OperationFilter)}
                className="h-9 rounded-[8px] border border-[var(--wf-input-border)] bg-[var(--wf-input-bg)] px-2.5 text-xs text-[var(--wf-text)]"
              >
                <option value="all">All Operations</option>
                <option value="read_only">Read-only</option>
                <option value="mutation">Approval-gated Mutation</option>
              </select>
            </div>
          </div>

          <p className="text-xs text-[var(--wf-text-muted)]">
            Showing {filtered.length} of {capabilities.length} registered actions. Effective
            availability is evaluated server-side for role{" "}
            <span className="font-mono font-medium text-[var(--wf-text)]">{effectiveRole}</span>.
          </p>
        </CardContent>
      </Card>

      {grouped.length === 0 ? (
        <EmptyState
          title="No matching capabilities"
          description="Adjust your search query or filters to inspect registered actions."
        />
      ) : (
        <div className="space-y-6">
          {grouped.map((group) => (
            <section
              key={group.domain}
              aria-labelledby={`domain-${group.domain.replace(/\s+/g, "-").toLowerCase()}`}
              className="space-y-3"
            >
              <div className="flex items-center justify-between">
                <h2
                  id={`domain-${group.domain.replace(/\s+/g, "-").toLowerCase()}`}
                  className="font-heading text-sm font-semibold text-[var(--wf-text)]"
                >
                  {group.domain}
                </h2>
                <span className="font-mono text-xs text-[var(--wf-text-muted)]">
                  {group.items.length} action{group.items.length === 1 ? "" : "s"}
                </span>
              </div>

              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                {group.items.map((cap) => (
                  <Card
                    key={cap.action_id}
                    className={cn(!cap.available_for_current_role && "opacity-90")}
                  >
                    <CardHeader className="pb-2">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <CardTitle className="text-sm">{cap.name}</CardTitle>
                          <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
                            {cap.action_id}
                          </p>
                        </div>

                        {cap.available_for_current_role ? (
                          <span className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--wf-success)]/30 bg-[var(--wf-success-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--wf-success)]">
                            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                            Available
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--wf-error)]/30 bg-[var(--wf-error-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--wf-error)]">
                            <Lock className="h-3 w-3" aria-hidden="true" />
                            Restricted
                          </span>
                        )}
                      </div>
                    </CardHeader>

                    <CardContent className="space-y-3 pt-2 text-xs">
                      <p className="text-[var(--wf-text-secondary)]">{cap.description}</p>

                      {!cap.available_for_current_role && cap.restriction_reason ? (
                        <div className="rounded-[8px] border border-[var(--wf-error)]/25 bg-[var(--wf-error-bg)] px-3 py-2 text-[11px] text-[var(--wf-error)]">
                          {cap.restriction_reason}
                        </div>
                      ) : null}

                      <div className="flex flex-wrap gap-1.5">
                        <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                          {cap.is_read_only ? "Read-only" : "Mutation"}
                        </span>
                        <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                          {cap.requires_approval ? "Approval Required" : "No Approval Gate"}
                        </span>
                        <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                          Risk: {cap.risk_level}
                        </span>
                        <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                          Est. DB trips: {cap.estimated_db_round_trips}
                        </span>
                      </div>

                      <div className="grid grid-cols-1 gap-2 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-2.5 sm:grid-cols-2">
                        <div>
                          <p className="text-[11px] font-medium text-[var(--wf-text-muted)]">
                            Required Inputs
                          </p>
                          <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                            {cap.required_artifacts.length > 0
                              ? cap.required_artifacts.join(", ")
                              : "None (entry action)"}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] font-medium text-[var(--wf-text-muted)]">
                            Output Artifacts
                          </p>
                          <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                            {cap.produced_artifacts.length > 0
                              ? cap.produced_artifacts.join(", ")
                              : "None"}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] font-medium text-[var(--wf-text-muted)]">
                            Retry &amp; Fallback
                          </p>
                          <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                            {cap.retry_safe ? `Retry-safe (max ${cap.max_attempts})` : "Non-retryable"}
                            {cap.fallback_action_id ? ` · Fallback: ${cap.fallback_action_id}` : ""}
                          </p>
                        </div>
                        <div>
                          <p className="text-[11px] font-medium text-[var(--wf-text-muted)]">
                            Permitted Roles
                          </p>
                          <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                            {cap.allowed_roles.join(", ")}
                          </p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
