import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextRequest } from "next/server";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { OverviewView } from "@/components/dashboard/overview-view";
import { LoginForm } from "@/features/auth/login-form";
import { IntentCommandBar } from "@/features/intents/intent-command-bar";
import { WorkflowsView } from "@/features/intents/workflows-view";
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
  usePathname: () => "/",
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
    expect(screen.getByRole("button", { name: /execute \(milestone 3\)/i })).toBeDisabled();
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
