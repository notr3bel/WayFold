import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextRequest } from "next/server";
import { StrictMode, type ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { OverviewView } from "@/components/dashboard/overview-view";
import { AuditTrailView } from "@/features/audit/audit-trail-view";
import { ImpactLabTab } from "@/features/intelligence/impact-lab-tab";
import { IntelligenceStudioView } from "@/features/intelligence/intelligence-studio-view";
import { LoginForm } from "@/features/auth/login-form";
import { SettingsView } from "@/features/auth/settings-view";
import { ThemeSwitcher } from "@/components/shared/theme-switcher";
import {
  DEFAULT_PREFERENCES,
  PREFERENCES_STORAGE_KEY,
  loadPreferences,
  resolveTheme,
  sanitizePreferences,
} from "@/lib/preferences";
import { useUiStore } from "@/stores/ui-store";
import { IntentCommandBar } from "@/features/intents/intent-command-bar";
import { PerformanceInsightsCard } from "@/features/intents/performance-insights-card";
import { WorkflowExecutionPanel } from "@/features/intents/workflow-execution-panel";
import { WorkflowPlanPreview } from "@/features/intents/workflow-plan-preview";
import { WorkflowsView } from "@/features/intents/workflows-view";
import { AdaptiveWorkspaceView } from "@/features/workspace/adaptive-workspace-view";
import {
  WorkspaceSectionRenderer,
  renderWorkspaceSection,
  validateTrustedExportUrl,
} from "@/features/workspace/component-registry";
import * as apiClient from "@/services/api-client";
import { ReportsView } from "@/features/reports/reports-view";
import { updateSession } from "@/lib/supabase/middleware";
import { intentsApi } from "@/services/intents";
import { workspaceApi } from "@/services/workspace";
import type { IntentPlanResponse } from "@/types/intent";

const pushMock = vi.fn();
const refreshMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, refresh: refreshMock }),
  useSearchParams: () => new URLSearchParams(),
  usePathname: () => "/overview",
}));

vi.mock("recharts", () => ({
  ResponsiveContainer: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  AreaChart: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  Area: () => <div />,
  CartesianGrid: () => <div />,
  XAxis: () => <div />,
  YAxis: () => <div />,
  Tooltip: () => <div />,
}));

function renderWithQuery(ui: ReactNode) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>);
}

const SAMPLE_PLAN_RESPONSE: IntentPlanResponse = {
  outcome: "planned",
  message: "Workflow plan compiled, validated, and persisted.",
  unsupported_capabilities: [],
  denied_reasons: [],
  clarification: null,
  plan: {
    workflow_id: "11111111-1111-1111-1111-111111111111",
    plan_version: "1.0",
    status: "planned",
    objective: "Investigate failed transactions over the last seven days",
    normalized_intent: {
      schema_version: "1.0",
      intent_type: "FAILURE_INVESTIGATION",
      primary_objective: "Investigate failed transactions",
      sub_intents: ["FAILURE_INVESTIGATION"],
      period_start: "2026-11-24T00:00:00Z",
      period_end: "2026-12-01T00:00:00Z",
      time_label: "Last 7 days",
      transaction_status: "failed",
      payment_gateway: null,
      payment_method: null,
      customer_query: null,
      product_query: null,
      product_category: null,
      ranking_metric: null,
      ranking_limit: null,
      include_affected_customers: true,
      include_root_cause_evidence: true,
      requested_output: "workspace_view",
      report_type: null,
      unsupported_capabilities: [],
    },
    organization_id: "22222222-2222-2222-2222-222222222222",
    initiated_by: "33333333-3333-3333-3333-333333333333",
    authoritative_role: "ADMIN",
    risk_level: "medium",
    permission_outcome: "allowed",
    requires_approval: false,
    steps: [
      {
        step_key: "b0_query_failed_tx",
        step_index: 0,
        action_id: "query_transactions",
        action_name: "Query Transactions",
        description: "Filter failed transactions",
        parameters: { status: "failed" },
        depends_on: [],
        input_artifacts: [],
        output_artifacts: ["transaction_set"],
        risk_level: "low",
        is_read_only: true,
        planning_status: "ready",
      },
      {
        step_key: "b0_analyze_failures",
        step_index: 1,
        action_id: "analyze_failures",
        action_name: "Analyze Failure Patterns",
        description: "Aggregate failure codes",
        parameters: {},
        depends_on: ["b0_query_failed_tx"],
        input_artifacts: ["transaction_set"],
        output_artifacts: ["failure_analysis"],
        risk_level: "medium",
        is_read_only: true,
        planning_status: "ready",
      },
    ],
    parallel_groups: [["b0_query_failed_tx"], ["b0_analyze_failures"]],
    cost_estimate: {
      estimated_db_round_trips: 3,
      original_action_count: 2,
      optimized_action_count: 2,
      eliminated_redundant_actions: 0,
      parallel_groups_count: 2,
    },
    presentation_views: ["transactions_table", "failure_breakdown"],
    diagnostics: {
      compiler_latency_ms: 420,
      planner_latency_ms: 2,
      total_latency_ms: 422,
      provider_calls: 1,
      provider_model: "gemini-flash-lite-latest",
      input_tokens: 120,
      output_tokens: 60,
      optimization_notes: [],
    },
    created_at: "2026-12-01T12:00:00Z",
  },
};

describe("LoginForm", () => {
  it("validates email and password before submitting", async () => {
    renderWithQuery(<LoginForm />);
    fireEvent.change(screen.getByLabelText(/work email/i), {
      target: { value: "invalid-email" },
    });
    fireEvent.change(screen.getByLabelText(/password/i), {
      target: { value: "short" },
    });
    fireEvent.click(screen.getByRole("button", { name: /sign in to workspace/i }));

    expect(
      await screen.findByText(/enter a valid corporate email address/i)
    ).toBeInTheDocument();
    expect(
      await screen.findByText(/password must be at least 8 characters/i)
    ).toBeInTheDocument();
  });
});

describe("OverviewView", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders error state when dashboard summary fails instead of fake numbers", async () => {
    vi.spyOn(workspaceApi, "getDashboardSummary").mockRejectedValue(
      new Error("Backend unreachable")
    );
    vi.spyOn(workspaceApi, "getRevenueTrends").mockResolvedValue([]);
    vi.spyOn(workspaceApi, "getStatusDistribution").mockResolvedValue([]);
    vi.spyOn(workspaceApi, "getOperationalAlerts").mockResolvedValue([]);
    vi.spyOn(workspaceApi, "getRecentTransactions").mockResolvedValue([]);

    renderWithQuery(<OverviewView />);

    expect(await screen.findByText(/could not load dashboard metrics/i)).toBeInTheDocument();
    expect(screen.getByText(/backend unreachable/i)).toBeInTheDocument();
  });

  it("updates date range filter", async () => {
    const summarySpy = vi.spyOn(workspaceApi, "getDashboardSummary").mockResolvedValue({
      total_revenue_cents: 125000,
      total_transactions: 10,
      succeeded_transactions: 9,
      failed_transactions: 1,
      pending_transactions: 0,
      refunded_transactions: 0,
      success_rate_bps: 9000,
      active_customers: 5,
      currency: "USD",
      period_start: "2026-11-01T00:00:00Z",
      period_end: "2026-12-01T00:00:00Z",
    });
    vi.spyOn(workspaceApi, "getRevenueTrends").mockResolvedValue([]);
    vi.spyOn(workspaceApi, "getStatusDistribution").mockResolvedValue([]);
    vi.spyOn(workspaceApi, "getOperationalAlerts").mockResolvedValue([]);
    vi.spyOn(workspaceApi, "getRecentTransactions").mockResolvedValue([]);

    renderWithQuery(<OverviewView />);

    expect(await screen.findByText("$1,250.00")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Last 7 days" }));
    await waitFor(() => {
      expect(summarySpy).toHaveBeenCalledWith(7);
    });

    expect(screen.queryByLabelText("Intent command bar")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: /open intent canvas/i })).toHaveAttribute(
      "href",
      "/intent"
    );
  });
});

describe("IntentCommandBar & WorkflowPlanPreview", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("disables submit for short input, renders execution stages, and collapses examples", async () => {
    vi.spyOn(intentsApi, "plan").mockResolvedValue(SAMPLE_PLAN_RESPONSE);
    renderWithQuery(<IntentCommandBar />);

    const planBtn = screen.getByRole("button", { name: /plan workflow/i });
    expect(planBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/intent command bar/i), {
      target: { value: "Investigate failed transactions over the last 7 days" },
    });
    expect(planBtn).not.toBeDisabled();
    fireEvent.click(planBtn);

    expect(
      await screen.findByText(/execution stages — topological waves/i)
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /execute workflow/i })).toBeEnabled();
    expect(screen.getByRole("button", { name: /show example objectives/i })).toBeInTheDocument();

    // Switch to accessible Ordered List fallback & toggle Raw JSON
    fireEvent.click(screen.getByRole("button", { name: /ordered list/i }));
    expect(screen.getByText(/root step \(no dependencies\)/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /raw json/i }));
    expect(screen.getByRole("button", { name: /readable view/i })).toBeInTheDocument();
  });

  it("handles clarification, permission denial, unsupported, and provider failure", async () => {
    const planSpy = vi.spyOn(intentsApi, "plan").mockResolvedValue({
      outcome: "clarification_required",
      message: "Clarification required",
      plan: null,
      unsupported_capabilities: [],
      denied_reasons: [],
      clarification: {
        clarification_token: "tok_12345678",
        missing_field: "ranking_metric",
        question: "Rank by revenue or units sold?",
        choices: [{ value: "revenue", label: "Revenue (USD)" }],
        original_objective: "Compare our best products",
      },
    });
    const clarifySpy = vi.spyOn(intentsApi, "clarify").mockResolvedValue(SAMPLE_PLAN_RESPONSE);

    renderWithQuery(<IntentCommandBar />);

    fireEvent.change(screen.getByLabelText(/intent command bar/i), {
      target: { value: "Compare our best products" },
    });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));

    expect(await screen.findByText(/rank by revenue or units sold\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /revenue \(usd\)/i }));
    await waitFor(() => expect(clarifySpy).toHaveBeenCalledWith("tok_12345678", "revenue", expect.any(AbortSignal)));

    // Permission denied
    planSpy.mockResolvedValueOnce({
      outcome: "denied",
      message: "Denied for VIEWER",
      plan: null,
      clarification: null,
      unsupported_capabilities: [],
      denied_reasons: ["Role 'VIEWER' is not permitted to plan 'Generate Report Snapshot'."],
    });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));
    expect(await screen.findByText(/permission denied/i)).toBeInTheDocument();

    // Unsupported
    planSpy.mockResolvedValueOnce({
      outcome: "unsupported",
      message: "Unsupported operation",
      plan: null,
      clarification: null,
      unsupported_capabilities: ["Deleting transactions is unsupported."],
      denied_reasons: [],
    });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));
    expect(await screen.findByText(/unsupported objective/i)).toBeInTheDocument();

    // Provider failure
    planSpy.mockRejectedValueOnce(new Error("Intent compilation timed out."));
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));
    expect(await screen.findByText(/intent compilation timed out/i)).toBeInTheDocument();
  });

  it("prevents double-submit, preserves choices on recoverable clarify error, and clears stale choices on expired session", async () => {
    vi.spyOn(intentsApi, "plan").mockResolvedValue({
      outcome: "clarification_required",
      message: "Clarification required",
      plan: null,
      unsupported_capabilities: [],
      denied_reasons: [],
      clarification: {
        clarification_token: "tok_report_1234",
        missing_field: "report_type",
        question: "Which report would you like to generate?",
        choices: [
          { value: "revenue_summary", label: "Revenue Summary" },
          { value: "gateway_health", label: "Gateway Health" },
        ],
        original_objective: "Generate a report",
      },
    });

    let resolveFirstClarify!: (val: typeof SAMPLE_PLAN_RESPONSE) => void;
    const pendingClarify = new Promise<typeof SAMPLE_PLAN_RESPONSE>((res) => {
      resolveFirstClarify = res;
    });

    const clarifySpy = vi
      .spyOn(intentsApi, "clarify")
      .mockRejectedValueOnce(new Error("Temporary server error"))
      .mockImplementationOnce(() => pendingClarify)
      .mockRejectedValueOnce(new Error("Clarification session expired or not found."));

    renderWithQuery(<IntentCommandBar />);

    const input = screen.getByLabelText(/intent command bar/i) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "Generate a report" } });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));

    expect(await screen.findByText(/which report would you like to generate\?/i)).toBeInTheDocument();

    // 1. Recoverable backend error preserves objective and keeps clarification choices for retry
    fireEvent.click(screen.getByRole("button", { name: /revenue summary/i }));
    expect(await screen.findByText(/temporary server error/i)).toBeInTheDocument();
    expect(input.value).toBe("Generate a report");
    expect(screen.getByRole("button", { name: /revenue summary/i })).toBeEnabled();

    // 2. Retry disables choice buttons while in-flight and prevents double-click
    const revBtn = screen.getByRole("button", { name: /revenue summary/i });
    const gwBtn = screen.getByRole("button", { name: /gateway health/i });
    fireEvent.click(revBtn);
    expect(revBtn).toBeDisabled();
    expect(gwBtn).toBeDisabled();
    fireEvent.click(gwBtn);
    expect(clarifySpy).toHaveBeenCalledTimes(2);

    resolveFirstClarify(SAMPLE_PLAN_RESPONSE);
    await waitFor(() => expect(screen.queryByText(/which report would you like to generate\?/i)).not.toBeInTheDocument());

    // 3. Expired session clears stale choices and preserves objective for resubmission
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));
    expect(await screen.findByText(/which report would you like to generate\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /revenue summary/i }));
    expect(
      await screen.findByText(/clarification session expired or not found\. submit your objective again/i)
    ).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /revenue summary/i })).not.toBeInTheDocument();
    expect(input.value).toBe("Generate a report");
  });

  it("ignores stale in-flight clarification response when objective changes", async () => {
    vi.spyOn(intentsApi, "plan").mockResolvedValue({
      outcome: "clarification_required",
      message: "Clarification required",
      plan: null,
      unsupported_capabilities: [],
      denied_reasons: [],
      clarification: {
        clarification_token: "tok_stale_guard",
        missing_field: "report_type",
        question: "Which report would you like to generate?",
        choices: [{ value: "revenue_summary", label: "Revenue Summary" }],
        original_objective: "Generate a report",
      },
    });

    let resolveStale!: (val: typeof SAMPLE_PLAN_RESPONSE) => void;
    vi.spyOn(intentsApi, "clarify").mockImplementationOnce(
      () =>
        new Promise((res) => {
          resolveStale = res;
        })
    );

    renderWithQuery(<IntentCommandBar />);
    const input = screen.getByLabelText(/intent command bar/i) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "Generate a report" } });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));

    expect(await screen.findByText(/which report would you like to generate\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /revenue summary/i }));

    // Edit objective while clarification is in-flight
    fireEvent.change(input, { target: { value: "Compare payment gateways" } });
    expect(screen.queryByText(/which report would you like to generate\?/i)).not.toBeInTheDocument();

    // Resolving the stale clarify call must not resurrect the old planned workflow
    resolveStale(SAMPLE_PLAN_RESPONSE);
    await waitFor(() => {
      expect(screen.queryByText(/approve plan/i)).not.toBeInTheDocument();
    });
  });

  it("handles clarification locking and recovery in Intelligence Studio IntentPlaygroundTab", async () => {
    const { IntentPlaygroundTab } = await import("@/features/intelligence/intent-playground-tab");
    vi.spyOn(intentsApi, "plan").mockResolvedValue({
      outcome: "clarification_required",
      message: "Clarification required",
      plan: null,
      unsupported_capabilities: [],
      denied_reasons: [],
      clarification: {
        clarification_token: "tok_studio_1",
        missing_field: "report_type",
        question: "Which report would you like to generate?",
        choices: [
          { value: "revenue_summary", label: "Revenue Summary" },
          { value: "gateway_health", label: "Gateway Health" },
        ],
        original_objective: "Generate a report",
      },
    });
    vi.spyOn(intentsApi, "clarify")
      .mockRejectedValueOnce(new Error("Temporary studio error"))
      .mockResolvedValueOnce(SAMPLE_PLAN_RESPONSE);

    renderWithQuery(<IntentPlaygroundTab />);
    const input = screen.getByLabelText(/business objective for intent playground/i) as HTMLInputElement;
    fireEvent.change(input, { target: { value: "Generate a report" } });
    fireEvent.click(screen.getByRole("button", { name: /compile & plan/i }));

    expect(await screen.findByText(/which report would you like to generate\?/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /gateway health/i }));
    expect(await screen.findByText(/temporary studio error/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /gateway health/i })).toBeEnabled();

    fireEvent.click(screen.getByRole("button", { name: /gateway health/i }));
    await waitFor(() => {
      expect(screen.queryByText(/which report would you like to generate\?/i)).not.toBeInTheDocument();
    });
  });
});

describe("WorkflowsView", () => {
  it("renders persisted workflow history rows", async () => {
    vi.spyOn(intentsApi, "listWorkflows").mockResolvedValue({
      items: [
        {
          id: "wf-1",
          intent_text: "Analyze revenue over the last 30 days",
          status: "planned",
          plan_version: "1.0",
          risk_level: "low",
          action_count: 2,
          planning_latency_ms: 310,
          provider_model: "gemini-flash-lite-latest",
          initiated_by: "u1",
          initiator_email: "admin@wayfold.example",
          created_at: "2026-12-01T12:00:00Z",
          updated_at: "2026-12-01T12:00:00Z",
        },
      ],
      pagination: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
    });

    renderWithQuery(<WorkflowsView />);
    expect(await screen.findByText("Analyze revenue over the last 30 days")).toBeInTheDocument();
    expect(screen.getByText("admin@wayfold.example")).toBeInTheDocument();
  });
});

describe("ReportsView RBAC", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(workspaceApi, "getReportSummary").mockResolvedValue({
      period_start: "2026-11-01T00:00:00Z",
      period_end: "2026-12-01T00:00:00Z",
      total_revenue_cents: 50000,
      refunded_cents: 0,
      net_revenue_cents: 50000,
      total_transactions: 4,
      success_rate_bps: 10000,
      by_gateway: [],
      by_payment_method: [],
    });
    vi.spyOn(workspaceApi, "listReports").mockResolvedValue([]);
  });

  it("disables CSV export and snapshot generation for VIEWER role", async () => {
    vi.spyOn(workspaceApi, "getMe").mockResolvedValue({
      user_id: "u1",
      email: "viewer@spectov.test",
      full_name: "Victor Viewer",
      role: "VIEWER",
      organization: { id: "o1", name: "Meridian Commerce", slug: "spectov-ops" },
    });

    renderWithQuery(<ReportsView />);

    expect(await screen.findByText(/your role/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /export csv/i })).toBeDisabled();
    expect(screen.getByRole("button", { name: /generate snapshot/i })).toBeDisabled();
  });
});

describe("Protected navigation middleware", () => {
  it("redirects unauthenticated workspace requests to /login", async () => {
    const req = new NextRequest("http://localhost:3000/transactions");
    const res = await updateSession(req);
    expect(res.status).toBe(307);
    expect(res.headers.get("location")).toContain("/login?redirectTo=%2Ftransactions");
  });
});

describe("WorkflowPlanPreview execution", () => {
  it("executes a planned workflow and displays verified results", async () => {
    vi.restoreAllMocks();
    vi.spyOn(intentsApi, "streamExecuteWorkflow").mockRejectedValue(
      new TypeError("stream unavailable")
    );
    vi.spyOn(intentsApi, "getWorkflowExecution").mockResolvedValue({
      ...SAMPLE_PLAN_RESPONSE.plan!,
      plan_digest: "abc123",
      approval_status: "not_required",
      approved_by: null,
      approved_at: null,
      execution_attempt_id: null,
      started_at: null,
      completed_at: null,
      execution_duration_ms: null,
      verification_status: null,
      result_summary: null,
      error_code: null,
      error_message: null,
      workspace_contract: null,
      steps: [],
    });
    const execSpy = vi.spyOn(intentsApi, "executeWorkflow").mockResolvedValue({
      workflow_id: SAMPLE_PLAN_RESPONSE.plan!.workflow_id,
      objective: SAMPLE_PLAN_RESPONSE.plan!.objective,
      status: "completed",
      plan_version: "1.0",
      plan_digest: "abc123",
      risk_level: "medium",
      requires_approval: false,
      approval_status: "not_required",
      approved_by: null,
      approved_at: null,
      execution_attempt_id: "44444444-4444-4444-4444-444444444444",
      started_at: "2026-12-01T00:00:00Z",
      completed_at: "2026-12-01T00:00:01Z",
      execution_duration_ms: 42,
      verification_status: "passed",
      result_summary: "1/1 action(s) succeeded in 42ms (verification: passed).",
      error_code: null,
      error_message: null,
      workspace_contract: null,
      steps: [
        {
          step_key: "b0_query_failed_tx",
          step_index: 0,
          action_id: "query_transactions",
          action_name: "Query Transactions",
          status: "succeeded",
          risk_level: "low",
          is_read_only: true,
          depends_on: [],
          started_at: "2026-12-01T00:00:00Z",
          completed_at: "2026-12-01T00:00:01Z",
          duration_ms: 15,
          verification_status: "passed",
          verification_notes: ["Filter invariants verified."],
          error_code: null,
          error_message: null,
          output_artifact: {
            artifact_type: "transaction_set",
            total_matching: 1,
            returned_count: 1,
            total_amount_cents: 25000,
            records: [
              {
                id: "55555555-5555-5555-5555-555555555555",
                reference: "TX-FAIL-0",
                customer_id: "66666666-6666-6666-6666-666666666666",
                customer_name: "Acme Retail",
                status: "failed",
                amount_cents: 25000,
                currency: "USD",
                payment_method: "card",
                payment_gateway: "PayPulse",
                occurred_at: "2026-12-01T00:00:00Z",
              },
            ],
          },
        },
      ],
    });

    renderWithQuery(<WorkflowPlanPreview plan={SAMPLE_PLAN_RESPONSE.plan!} />);
    const btn = screen.getByRole("button", { name: /execute workflow/i });
    fireEvent.click(btn);

    expect(await screen.findByText(/execution results/i)).toBeInTheDocument();
    expect(screen.getByText(/TX-FAIL-0/)).toBeInTheDocument();
    expect(execSpy).toHaveBeenCalledTimes(1);
  });
});

describe("AdaptiveWorkspaceView & ComponentRegistry", () => {
  it("renders unknown component types safely without crashing", () => {
    render(
      <>
        {renderWorkspaceSection({
          section: {
            component_id: "sec_unknown",
            component_type: "untrusted_widget",
            title: "Unknown Section",
            source_artifact: "missing",
            source_step_key: "missing",
            priority: 1,
            layout_span: "full",
          },
          artifact: undefined,
        })}
      </>
    );
    expect(screen.getByText(/unsupported workspace component type/i)).toBeInTheDocument();
  });

  it("restores adaptive investigation workspace, toggles inspector, and triggers follow-up", async () => {
    vi.restoreAllMocks();
    vi.spyOn(intentsApi, "getWorkflowWorkspace").mockResolvedValue({
      workflow_id: SAMPLE_PLAN_RESPONSE.plan!.workflow_id,
      status: "completed",
      objective: "Investigate failed transactions over the last 7 days",
      normalized_time_window: "Last 7 days",
      authoritative_role: "ADMIN",
      risk_level: "medium",
      requires_approval: false,
      approval_status: "not_required",
      verification_status: "passed",
      planning_latency_ms: 12,
      execution_duration_ms: 85,
      workspace: {
        schema_version: "2.0",
        artifact_type: "workspace_layout",
        workspace_id: "ws-1",
        workflow_run_id: SAMPLE_PLAN_RESPONSE.plan!.workflow_id,
        workspace_type: "investigation",
        layout_variant: "investigation",
        requested_output: "workspace_view",
        sections: [
          {
            component_id: "sec_failure_findings",
            component_type: "failure_investigation_findings",
            title: "Failure Investigation Findings",
            source_artifact: "failure_analysis",
            source_step_key: "failure_analysis",
            priority: 1,
            layout_span: "full",
          },
        ],
        components: [],
        contextual_actions: [
          {
            action_key: "compare_gateways",
            label: "Compare payment gateways",
            description: "Compare gateways",
            objective_template: "Compare payment gateway success rates this month",
            requires_approval: false,
          },
        ],
        available_artifacts: ["failure_analysis"],
      },
      artifacts: {
        failure_analysis: {
          artifact_type: "failure_analysis",
          total_transactions_in_scope: 100,
          failed_transaction_count: 10,
          failure_rate_bps: 1000,
          affected_customer_count: 8,
          affected_amount_cents: 50000,
          observed_facts: ["10 of 100 transactions failed."],
          inferred_findings: ["Gateway PayPulse Gateway recorded elevated timeouts."],
          confidence_level: "high",
        },
      },
      plan: SAMPLE_PLAN_RESPONSE.plan!,
      execution: {
        workflow_id: SAMPLE_PLAN_RESPONSE.plan!.workflow_id,
        objective: "Investigate failed transactions over the last 7 days",
        status: "completed",
        plan_version: "1.0",
        plan_digest: "abc",
        risk_level: "medium",
        requires_approval: false,
        approval_status: "not_required",
        approved_by: null,
        approved_at: null,
        execution_attempt_id: "44444444-4444-4444-4444-444444444444",
        started_at: "2026-12-01T00:00:00Z",
        completed_at: "2026-12-01T00:00:01Z",
        execution_duration_ms: 85,
        verification_status: "passed",
        result_summary: "1/1 succeeded",
        error_code: null,
        error_message: null,
        steps: [],
        workspace_contract: null,
      },
    });
    const planSpy = vi.spyOn(intentsApi, "plan").mockResolvedValue(SAMPLE_PLAN_RESPONSE);

    renderWithQuery(
      <AdaptiveWorkspaceView workflowId={SAMPLE_PLAN_RESPONSE.plan!.workflow_id} />
    );

    expect(await screen.findByText(/failure investigation findings/i)).toBeInTheDocument();
    expect(screen.getByText(/10 of 100 transactions failed\./i)).toBeInTheDocument();

    // Expand Execution Inspector
    fireEvent.click(screen.getByRole("button", { name: /execution inspector/i }));
    expect(screen.getByText(/show sanitized execution json/i)).toBeInTheDocument();

    // Trigger contextual follow-up action
    fireEvent.click(screen.getByRole("button", { name: /compare payment gateways/i }));
    await waitFor(() => {
      expect(planSpy).toHaveBeenCalledWith(
        "Compare payment gateway success rates this month",
        expect.any(AbortSignal),
        "11111111-1111-1111-1111-111111111111"
      );
    });
  });

  it("transitions from product comparison to revenue report (with ReportDownloadActionCard) and back without hook-order errors under StrictMode", async () => {
    vi.restoreAllMocks();
    const consoleErrorSpy = vi.spyOn(console, "error").mockImplementation(() => {});

    const productComparisonWs = {
      workflow_id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
      status: "completed" as const,
      objective: "Compare top 3 products by revenue",
      normalized_time_window: "Last 30 days",
      authoritative_role: "ADMIN" as const,
      risk_level: "low" as const,
      requires_approval: false,
      approval_status: "not_required" as const,
      verification_status: "passed" as const,
      planning_latency_ms: 10,
      execution_duration_ms: 50,
      workspace: {
        schema_version: "2.0" as const,
        artifact_type: "workspace_layout" as const,
        workspace_id: "ws-comp",
        workflow_run_id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        workspace_type: "comparison" as const,
        layout_variant: "comparison" as const,
        requested_output: "workspace_view",
        sections: [
          {
            component_id: "sec_product_ranking_cards",
            component_type: "product_ranking_cards",
            title: "Top Ranked Products",
            source_artifact: "ranked_products",
            source_step_key: "ranked_products",
            priority: 0,
            layout_span: "full" as const,
          },
        ],
        components: [],
        contextual_actions: [],
        available_artifacts: ["ranked_products"],
      },
      artifacts: {
        ranked_products: {
          artifact_type: "ranked_products",
          ranking_metric: "revenue",
          total_period_revenue_cents: 100000,
          items: [
            {
              rank: 1,
              product_id: "p1",
              sku: "SKU-1",
              name: "Enterprise Suite",
              category: "software",
              unit_price_cents: 50000,
              revenue_cents: 100000,
              units_sold: 2,
              transaction_count: 2,
              average_selling_price_cents: 50000,
              revenue_share_bps: 10000,
            },
          ],
        },
      },
      plan: SAMPLE_PLAN_RESPONSE.plan!,
      execution: {
        workflow_id: "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        objective: "Compare top 3 products by revenue",
        status: "completed" as const,
        plan_version: "1.0",
        plan_digest: "abc",
        risk_level: "low" as const,
        requires_approval: false,
        approval_status: "not_required" as const,
        approved_by: null,
        approved_at: null,
        execution_attempt_id: null,
        started_at: null,
        completed_at: null,
        execution_duration_ms: 50,
        verification_status: "passed" as const,
        result_summary: "1/1 succeeded",
        error_code: null,
        error_message: null,
        steps: [],
        workspace_contract: null,
      },
    };

    const reportWs = {
      ...productComparisonWs,
      workflow_id: "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
      objective: "Generate revenue report for previous month",
      workspace: {
        ...productComparisonWs.workspace,
        workspace_id: "ws-rep",
        workflow_run_id: "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
        workspace_type: "report" as const,
        layout_variant: "report" as const,
        sections: [
          {
            component_id: "sec_report_summary",
            component_type: "report_summary_card",
            title: "Persisted Report Snapshot",
            source_artifact: "report_record",
            source_step_key: "report_record",
            priority: 0,
            layout_span: "wide" as const,
          },
          {
            component_id: "sec_report_download",
            component_type: "report_download_action",
            title: "Authorized CSV Export",
            source_artifact: "report_record",
            source_step_key: "report_record",
            priority: 1,
            layout_span: "third" as const,
          },
        ],
        available_artifacts: ["report_record"],
      },
      artifacts: {
        report_record: {
          artifact_type: "report_record",
          report_id: "r1",
          title: "Monthly Revenue Report",
          report_type: "revenue_summary",
          net_revenue_cents: 100000,
          total_transactions: 10,
          export_endpoint: "/api/v1/reports/export.csv?start_date=2026-11-01&end_date=2026-11-30",
        },
      },
    };

    const getWsSpy = vi.spyOn(intentsApi, "getWorkflowWorkspace").mockImplementation(async (id) => {
      return id === reportWs.workflow_id ? reportWs : productComparisonWs;
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { rerender } = render(
      <StrictMode>
        <QueryClientProvider client={qc}>
          <AdaptiveWorkspaceView workflowId={productComparisonWs.workflow_id} />
        </QueryClientProvider>
      </StrictMode>
    );

    expect(await screen.findByText(/enterprise suite/i)).toBeInTheDocument();

    // Transition to report workspace containing ReportDownloadActionCard (uses useState)
    rerender(
      <StrictMode>
        <QueryClientProvider client={qc}>
          <AdaptiveWorkspaceView workflowId={reportWs.workflow_id} />
        </QueryClientProvider>
      </StrictMode>
    );

    expect(await screen.findByRole("button", { name: /download csv/i })).toBeInTheDocument();

    // Transition back to product comparison workspace
    rerender(
      <StrictMode>
        <QueryClientProvider client={qc}>
          <AdaptiveWorkspaceView workflowId={productComparisonWs.workflow_id} />
        </QueryClientProvider>
      </StrictMode>
    );

    expect(await screen.findByText(/enterprise suite/i)).toBeInTheDocument();
    expect(getWsSpy).toHaveBeenCalled();

    const hookErrors = consoleErrorSpy.mock.calls.filter((args) =>
      args.some((a) => String(a).toLowerCase().includes("hook"))
    );
    expect(hookErrors).toHaveLength(0);
    consoleErrorSpy.mockRestore();
  });

  it("handles dynamic section reordering and ReportDownloadActionCard download success, failure, and untrusted endpoint", async () => {
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "getAccessToken").mockResolvedValue("test-token");

    const createUrlMock = vi.fn(() => "blob:wayfold-test");
    const revokeUrlMock = vi.fn();
    Object.defineProperty(URL, "createObjectURL", { value: createUrlMock, writable: true });
    Object.defineProperty(URL, "revokeObjectURL", { value: revokeUrlMock, writable: true });

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response("ref,amount\nTX-1,100\n", { status: 200 }))
      .mockResolvedValueOnce(new Response("Forbidden", { status: 403 }));

    const downloadSection = {
      component_id: "sec_report_download",
      component_type: "report_download_action",
      title: "Authorized CSV Export",
      source_artifact: "report_record",
      source_step_key: "report_record",
      priority: 1,
      layout_span: "third" as const,
    };
    const summarySection = {
      component_id: "sec_report_summary",
      component_type: "report_summary_card",
      title: "Persisted Report Snapshot",
      source_artifact: "report_record",
      source_step_key: "report_record",
      priority: 0,
      layout_span: "wide" as const,
    };
    const validArtifact = {
      artifact_type: "report_record",
      report_id: "r1",
      title: "Monthly Revenue Report",
      report_type: "revenue_summary",
      net_revenue_cents: 100000,
      total_transactions: 10,
      export_endpoint: "/api/v1/reports/export.csv?start_date=2026-11-01&end_date=2026-11-30",
    };

    const { rerender } = render(
      <StrictMode>
        <div>
          <WorkspaceSectionRenderer key={summarySection.component_id} section={summarySection} artifact={validArtifact} />
          <WorkspaceSectionRenderer key={downloadSection.component_id} section={downloadSection} artifact={validArtifact} />
        </div>
      </StrictMode>
    );

    // Reorder sections
    rerender(
      <StrictMode>
        <div>
          <WorkspaceSectionRenderer key={downloadSection.component_id} section={downloadSection} artifact={validArtifact} />
          <WorkspaceSectionRenderer key={summarySection.component_id} section={summarySection} artifact={validArtifact} />
        </div>
      </StrictMode>
    );

    const btn = screen.getByRole("button", { name: /download csv/i });
    fireEvent.click(btn);
    await waitFor(() => {
      expect(createUrlMock).toHaveBeenCalledTimes(1);
      expect(revokeUrlMock).toHaveBeenCalledWith("blob:wayfold-test");
    });

    // Second click triggers 403 failure state
    fireEvent.click(screen.getByRole("button", { name: /download csv/i }));
    expect(await screen.findByText(/export failed \(403\)/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);

    // Untrusted endpoint fails safely
    rerender(
      <StrictMode>
        <WorkspaceSectionRenderer
          section={downloadSection}
          artifact={{ ...validArtifact, export_endpoint: "https://evil.example/steal" }}
        />
      </StrictMode>
    );
    expect(screen.getByText(/export endpoint unavailable/i)).toBeInTheDocument();

    // Strict URL validation rejects protocol-relative, traversal, unexpected routes, and extra params
    expect(
      validateTrustedExportUrl(
        "/api/v1/reports/export.csv?start_date=2026-11-01&end_date=2026-11-30",
        "http://localhost:8000"
      )
    ).toBe("http://localhost:8000/api/v1/reports/export.csv?start_date=2026-11-01&end_date=2026-11-30");
    expect(validateTrustedExportUrl("//evil.example/api/v1/reports/export.csv", "http://localhost:8000")).toBeNull();
    expect(validateTrustedExportUrl("/api/v1/reports/../users/export.csv", "http://localhost:8000")).toBeNull();
    expect(validateTrustedExportUrl("/api/v1/reports/export", "http://localhost:8000")).toBeNull();
    expect(validateTrustedExportUrl("/api/v1/reports/export.csv?evil=1", "http://localhost:8000")).toBeNull();
  });
});

describe("Milestone 5 Recovery, Audit Trail & Performance Insights", () => {
  it("renders recovered workflow summary, preserved attempt history, and resume button", () => {
    const onResumeMock = vi.fn();
    render(
      <WorkflowExecutionPanel
        execution={{
          workflow_id: "wf-rec-1",
          objective: "Investigate failed transactions",
          status: "completed",
          plan_version: "1.0",
          plan_digest: "abc",
          risk_level: "low",
          requires_approval: false,
          approval_status: "not_required",
          approved_by: null,
          approved_at: null,
          execution_attempt_id: "att-1",
          can_resume: false,
          started_at: "2026-12-02T10:00:00Z",
          completed_at: "2026-12-02T10:00:01Z",
          execution_duration_ms: 120,
          verification_status: "passed",
          result_summary: "2/2 action(s) succeeded in 120ms",
          error_code: null,
          error_message: null,
          recovery_summary: {
            recovered: true,
            recovered_failures: 1,
            retry_attempts: 1,
            fallback_count: 1,
            checkpoint_reuse_count: 1,
          },
          steps: [
            {
              step_key: "step_0",
              step_index: 0,
              action_id: "analyze_failures",
              action_name: "Analyze Failure Patterns",
              status: "succeeded",
              risk_level: "medium",
              is_read_only: true,
              depends_on: [],
              started_at: "2026-12-02T10:00:00Z",
              completed_at: "2026-12-02T10:00:01Z",
              duration_ms: 80,
              verification_status: "passed",
              verification_notes: ["Verified"],
              error_code: null,
              error_message: null,
              attempt_count: 2,
              recovery_metadata: {
                recovered: true,
                fallback_used: true,
                fallback_action_id: "analyze_failures_fallback",
                attempt_history: [
                  { attempt: 1, error_code: "ACTION_TIMEOUT", message: "Timed out on attempt 1" },
                ],
              },
              output_artifact: null,
            },
          ],
          workspace_contract: null,
        }}
      />
    );

    expect(screen.getByText(/workflow recovered successfully/i)).toBeInTheDocument();
    expect(screen.getByText(/2 attempts/i)).toBeInTheDocument();
    expect(screen.getByText(/Fallback: analyze_failures_fallback/i)).toBeInTheDocument();
    expect(screen.getByText(/Timed out on attempt 1/i)).toBeInTheDocument();

    render(
      <WorkflowExecutionPanel
        onResume={onResumeMock}
        execution={{
          workflow_id: "wf-int-1",
          objective: "Interrupted workflow",
          status: "interrupted",
          plan_version: "1.0",
          plan_digest: "abc",
          risk_level: "low",
          requires_approval: false,
          approval_status: "not_required",
          approved_by: null,
          approved_at: null,
          execution_attempt_id: "att-2",
          can_resume: true,
          started_at: "2026-12-02T10:00:00Z",
          completed_at: null,
          execution_duration_ms: null,
          verification_status: null,
          result_summary: null,
          error_code: "SIMULATED_INTERRUPTION",
          error_message: "Interrupted",
          steps: [],
          workspace_contract: null,
        }}
      />
    );

    const resumeBtn = screen.getByRole("button", { name: /resume workflow/i });
    fireEvent.click(resumeBtn);
    expect(onResumeMock).toHaveBeenCalledTimes(1);

    // Non-resumable permanent failure hides Resume Workflow and shows backend reason
    render(
      <WorkflowExecutionPanel
        onResume={onResumeMock}
        execution={{
          workflow_id: "wf-perm-1",
          objective: "Permanent failure workflow",
          status: "failed",
          plan_version: "1.0",
          plan_digest: "abc",
          risk_level: "low",
          requires_approval: false,
          approval_status: "not_required",
          approved_by: null,
          approved_at: null,
          execution_attempt_id: "att-3",
          can_resume: false,
          recovery_ineligibility_reason:
            "Permanent failure (SIMULATED_PERMANENT_FAILURE) cannot be resumed; start a fresh workflow instead.",
          started_at: "2026-12-02T10:00:00Z",
          completed_at: "2026-12-02T10:00:01Z",
          execution_duration_ms: 15,
          verification_status: "failed",
          result_summary: "0/4 action(s) succeeded",
          error_code: "SIMULATED_PERMANENT_FAILURE",
          error_message: "Synthetic permanent failure",
          steps: [],
          workspace_contract: null,
        }}
      />
    );
    expect(screen.getAllByRole("button", { name: /resume workflow/i })).toHaveLength(1);
    expect(screen.getByText(/start a fresh workflow instead/i)).toBeInTheDocument();
  });

  it("handles theme/density/motion preferences, invalid storage fallback, ThemeSwitcher sync, and SettingsView sections", async () => {
    window.localStorage.setItem(
      PREFERENCES_STORAGE_KEY,
      JSON.stringify({ theme: "invalid", density: "bogus", reducedMotion: 123 })
    );
    expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES);
    expect(sanitizePreferences(null)).toEqual(DEFAULT_PREFERENCES);
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");

    useUiStore.getState().resetPreferences();

    vi.spyOn(workspaceApi, "getMe").mockResolvedValue({
      user_id: "u1",
      email: "viewer@wayfold.example",
      full_name: "Demo Viewer",
      organization: { id: "o1", name: "Meridian Commerce", slug: "spectov-ops" },
      role: "VIEWER",
    });
    vi.spyOn(intentsApi, "getDemoFaultCapabilities").mockResolvedValue({
      enabled: false,
      scenarios: [],
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ThemeSwitcher />
        <SettingsView />
      </QueryClientProvider>
    );

    expect(await screen.findByText("Demo Viewer")).toBeInTheDocument();

    // Switch to Appearance tab and toggle Dark + Compact + Reduce Motion
    fireEvent.click(screen.getByRole("tab", { name: /appearance/i }));
    fireEvent.click(screen.getByRole("button", { name: /dark midnight petrol/i }));
    expect(document.documentElement.dataset.theme).toBe("dark");

    fireEvent.click(screen.getByRole("button", { name: /^compact$/i }));
    expect(document.documentElement.dataset.density).toBe("compact");

    fireEvent.click(screen.getByRole("button", { name: /reduce motion/i }));
    expect(document.documentElement.dataset.reducedMotion).toBe("reduce");

    // Verify ThemeSwitcher reflects dark mode
    expect(screen.getByRole("button", { name: /appearance theme \(dark\)/i })).toBeInTheDocument();

    // Reset restores defaults
    fireEvent.click(screen.getByRole("button", { name: /reset appearance preferences/i }));
    expect(document.documentElement.dataset.theme).toBe("light");
    expect(document.documentElement.dataset.density).toBe("comfortable");
    expect(document.documentElement.dataset.reducedMotion).toBe("system");

    // Navigate remaining tabs (Intelligence, Security & Access, About Wayfold)
    fireEvent.click(screen.getByRole("tab", { name: /intelligence/i }));
    expect(screen.getByText(/read-only policy/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /security & access/i }));
    expect(screen.getByText(/report generation, approvals, and csv export are restricted/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /about wayfold/i }));
    expect(screen.getByText(/a shorter way to everything/i)).toBeInTheDocument();
  });

  it("renders AuditTrailView summary, rows, and detail dialog, plus PerformanceInsightsCard empty state", async () => {
    vi.spyOn(intentsApi, "listAuditLogs").mockResolvedValue({
      items: [
        {
          id: "aud-1",
          organization_id: "org-1",
          actor_user_id: "usr-1",
          actor_email: "admin@wayfold.example",
          action: "workflow.resumed",
          resource_type: "workflow_run",
          resource_id: "wf-12345678-0000-0000-0000-000000000000",
          correlation_id: "corr-1",
          outcome: "info",
          metadata: { reused_checkpoints: ["step_0"] },
          created_at: "2026-12-02T10:00:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      summary: {
        total_events: 1,
        success_count: 0,
        failure_count: 0,
        recovery_count: 1,
      },
    });
    vi.spyOn(intentsApi, "getWorkflowInsights").mockResolvedValue({
      standard_workflows: {
        total_workflows: 0,
        executed_workflows: 0,
        completed_workflows: 0,
        success_rate_pct: null,
        recovered_workflows: 0,
        recovery_success_rate_pct: null,
        median_execution_ms: null,
        median_planning_ms: null,
        total_retry_attempts: 0,
        total_checkpoint_reuses: 0,
      },
      simulated_fault_experiments: {
        total_workflows: 0,
        executed_workflows: 0,
        completed_workflows: 0,
        success_rate_pct: null,
        recovered_workflows: 0,
        recovery_success_rate_pct: null,
        median_execution_ms: null,
        median_planning_ms: null,
        total_retry_attempts: 0,
        total_checkpoint_reuses: 0,
      },
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <AuditTrailView />
        <PerformanceInsightsCard />
      </QueryClientProvider>
    );

    expect(await screen.findByText("workflow.resumed")).toBeInTheDocument();
    expect(screen.getByText(/no executed workflows recorded yet/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /inspect/i }));
    expect(await screen.findByText(/sanitized technical metadata/i)).toBeInTheDocument();
  });
});

describe("Milestone 6.2 Intelligence Studio", () => {
  it("renders Engine Overview, filters Capability Explorer for VIEWER, and runs plan-only Intent Playground", async () => {
    vi.spyOn(intentsApi, "getStudioMetadata").mockResolvedValue({
      engine: {
        registered_action_count: 15,
        supported_intent_count: 15,
        effective_role: "VIEWER",
        max_workflow_steps: 10,
        max_workflow_edges: 20,
        execution_strategy: "Topological wave DAG execution",
        approval_controlled_count: 1,
        available_action_count: 9,
      },
      capabilities: [
        {
          action_id: "query_transactions",
          name: "Query Transactions",
          description: "Filter and paginate tenant transactions.",
          domain: "Transactions",
          allowed_roles: ["ADMIN", "ANALYST", "OPERATOR", "VIEWER"],
          available_for_current_role: true,
          restriction_reason: null,
          risk_level: "low",
          is_read_only: true,
          requires_approval: false,
          required_artifacts: [],
          produced_artifacts: ["transaction_set"],
          supported_views: ["transactions_table"],
          estimated_db_round_trips: 2,
          idempotent: true,
          retry_safe: true,
          max_attempts: 3,
          fallback_action_id: null,
          execution_enabled: true,
        },
        {
          action_id: "generate_report",
          name: "Generate Report Snapshot",
          description: "Persist an analytical report snapshot.",
          domain: "Reports",
          allowed_roles: ["ADMIN", "ANALYST", "OPERATOR"],
          available_for_current_role: false,
          restriction_reason: "Requires ADMIN, ANALYST, OPERATOR role. Current role 'VIEWER' is not permitted to invoke this capability.",
          risk_level: "medium",
          is_read_only: false,
          requires_approval: true,
          required_artifacts: ["revenue_summary"],
          produced_artifacts: ["report_record"],
          supported_views: ["report_snapshot_card"],
          estimated_db_round_trips: 2,
          idempotent: false,
          retry_safe: false,
          max_attempts: 1,
          fallback_action_id: null,
          execution_enabled: true,
        },
      ],
    });

    const executeSpy = vi.spyOn(intentsApi, "executeWorkflow");
    vi.spyOn(intentsApi, "plan").mockResolvedValue({
      outcome: "denied",
      message: "Authorization denied for VIEWER role.",
      plan: null,
      clarification: null,
      unsupported_capabilities: [],
      denied_reasons: ["Role 'VIEWER' is not permitted to plan 'Generate Report Snapshot' (generate_report)."],
    });
    vi.spyOn(intentsApi, "listWorkflows").mockResolvedValue({
      items: [],
      pagination: {
        page: 1,
        page_size: 5,
        total_items: 0,
        total_pages: 0,
      },
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <IntelligenceStudioView />
      </QueryClientProvider>
    );

    expect(await screen.findByText("Registry & Policy Metadata")).toBeInTheDocument();
    expect(screen.getByText("VIEWER")).toBeInTheDocument();

    // Switch to Capability Explorer
    fireEvent.click(screen.getByRole("tab", { name: /capability explorer/i }));
    expect(await screen.findByText("Generate Report Snapshot")).toBeInTheDocument();
    expect(screen.getByText(/Current role 'VIEWER' is not permitted/i)).toBeInTheDocument();

    // Search filter
    fireEvent.change(screen.getByLabelText(/search capabilities/i), {
      target: { value: "Query Transactions" },
    });
    expect(screen.getByText("Query Transactions")).toBeInTheDocument();
    expect(screen.queryByText("Generate Report Snapshot")).not.toBeInTheDocument();

    // Switch to Intent Playground and test denied plan-only behavior
    fireEvent.click(screen.getByRole("tab", { name: /intent playground/i }));
    fireEvent.change(screen.getByLabelText(/business objective for intent playground/i), {
      target: { value: "Generate a revenue report for the previous calendar month." },
    });
    fireEvent.click(screen.getByRole("button", { name: /compile & plan/i }));
    expect(await screen.findByText(/Authorization Denied by PolicyEngine/i)).toBeInTheDocument();
    expect(executeSpy).not.toHaveBeenCalled();

    // Switch to Execution & Recovery
    fireEvent.click(screen.getByRole("tab", { name: /execution & recovery/i }));
    expect(await screen.findByText(/Execution Verification vs\. Evidence Confidence/i)).toBeInTheDocument();
  });
});

describe("Milestone 6.3 Contextual Intelligence & Provenance", () => {
  it("passes sourceWorkflowId from contextual IntentCommandBar and clears context on user action", async () => {
    const planSpy = vi.spyOn(intentsApi, "plan").mockResolvedValue({
      outcome: "planned",
      message: "Planned",
      plan: {
        workflow_id: "wf-child-1",
        plan_version: "1.0",
        status: "planned",
        objective: "Compare payment gateways for the same period.",
        normalized_intent: {
          schema_version: "1.0",
          intent_type: "GATEWAY_COMPARISON",
          primary_objective: "Compare payment gateways for the same period.",
          sub_intents: [],
          period_start: "2026-11-25T00:00:00Z",
          period_end: "2026-12-02T23:59:59Z",
          time_label: "Last 7 days",
          transaction_status: null,
          payment_gateway: null,
          payment_method: null,
          customer_query: null,
          product_query: null,
          product_category: null,
          ranking_metric: null,
          ranking_limit: null,
          include_affected_customers: false,
          include_root_cause_evidence: false,
          requested_output: "workspace_view",
          report_type: null,
          unsupported_capabilities: [],
        },
        organization_id: "org-1",
        initiated_by: "user-1",
        authoritative_role: "ADMIN",
        risk_level: "medium",
        permission_outcome: "allowed",
        requires_approval: false,
        approval_status: "not_required",
        source_workflow_id: "wf-source-1",
        source_workflow_objective: "Investigate failed transactions",
        context_provenance: [
          {
            field: "reporting_period",
            label: "Reporting period",
            value: "Last 7 days",
            source: "inherited",
            source_workflow_id: "wf-source-1",
            source_label: "Investigate failed transactions",
          },
        ],
        steps: [
          {
            step_key: "b0_compare",
            step_index: 0,
            action_id: "compare_gateways",
            action_name: "Compare Payment Gateways",
            description: "Compare gateways",
            parameters: {},
            depends_on: [],
            input_artifacts: [],
            output_artifacts: ["gateway_comparison"],
            risk_level: "medium",
            is_read_only: true,
            planning_status: "ready",
          },
        ],
        parallel_groups: [["b0_compare"]],
        cost_estimate: {
          estimated_db_round_trips: 1,
          original_action_count: 1,
          optimized_action_count: 1,
          eliminated_redundant_actions: 0,
          parallel_groups_count: 1,
        },
        presentation_views: ["gateway_table"],
        diagnostics: {
          compiler_latency_ms: 1,
          planner_latency_ms: 1,
          total_latency_ms: 2,
          provider_calls: 1,
          provider_model: "test",
          input_tokens: null,
          output_tokens: null,
          optimization_notes: [],
        },
        created_at: "2026-12-03T10:00:00Z",
      },
      clarification: null,
      unsupported_capabilities: [],
      denied_reasons: [],
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <IntentCommandBar
          sourceContext={{
            workflowId: "wf-source-1",
            objective: "Investigate failed transactions",
            timeLabel: "Last 7 days",
          }}
        />
      </QueryClientProvider>
    );

    const input = screen.getByPlaceholderText(/what would you like to do next\?/i);
    fireEvent.change(input, { target: { value: "Compare payment gateways for the same period." } });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));

    expect(await screen.findByText(/inherited from source workflow/i)).toBeInTheDocument();
    expect(planSpy).toHaveBeenCalledWith(
      "Compare payment gateways for the same period.",
      expect.any(AbortSignal),
      "wf-source-1"
    );

    // Clear context and plan standalone
    fireEvent.click(screen.getByRole("button", { name: /clear context/i }));
    const standaloneInput = screen.getByPlaceholderText(/what would you like to accomplish\?/i);
    fireEvent.change(standaloneInput, { target: { value: "Show revenue trend over the last 30 days." } });
    fireEvent.click(screen.getByRole("button", { name: /plan workflow/i }));

    await waitFor(() => {
      expect(planSpy).toHaveBeenLastCalledWith(
        "Show revenue trend over the last 30 days.",
        expect.any(AbortSignal),
        null
      );
    });
  });
});

describe("Milestone 6.4 Impact Lab", () => {
  it("renders honest empty state when benchmark evidence is unavailable", async () => {
    vi.spyOn(intentsApi, "getImpactEvidence").mockResolvedValue({
      available: false,
      evidence: null,
    });
    vi.spyOn(intentsApi, "getWorkflowInsights").mockResolvedValue({
      standard_workflows: {
        total_workflows: 0,
        executed_workflows: 0,
        completed_workflows: 0,
        success_rate_pct: null,
        recovered_workflows: 0,
        recovery_success_rate_pct: null,
        median_execution_ms: null,
        median_planning_ms: null,
        total_retry_attempts: 0,
        total_checkpoint_reuses: 0,
      },
      simulated_fault_experiments: {
        total_workflows: 0,
        executed_workflows: 0,
        completed_workflows: 0,
        success_rate_pct: null,
        recovered_workflows: 0,
        recovery_success_rate_pct: null,
        median_execution_ms: null,
        median_planning_ms: null,
        total_retry_attempts: 0,
        total_checkpoint_reuses: 0,
      },
    });

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ImpactLabTab />
      </QueryClientProvider>
    );

    expect(
      await screen.findByText(/No benchmark evidence artifact available/i)
    ).toBeInTheDocument();
  });

  it("renders error retry state when Impact Lab evidence API fails", async () => {
    vi.spyOn(intentsApi, "getImpactEvidence").mockRejectedValue(new Error("Service unavailable"));
    vi.spyOn(intentsApi, "getWorkflowInsights").mockRejectedValue(new Error("Service unavailable"));

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <ImpactLabTab />
      </QueryClientProvider>
    );

    expect(await screen.findByText(/Service unavailable/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /retry/i })).toBeInTheDocument();
  });
});
