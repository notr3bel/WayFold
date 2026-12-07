import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { WorkflowPlanPreview } from "@/features/intents/workflow-plan-preview";
import { ApiError } from "@/services/api-client";
import { intentsApi } from "@/services/intents";
import type { WorkflowPlanDetail } from "@/types/intent";

const mockSignOut = vi.fn(async () => ({ error: null }));

vi.mock("@/lib/supabase/client", () => ({
  createClient: () => ({
    auth: {
      getSession: async () => ({
        data: { session: { access_token: "test-jwt-token" } },
      }),
      signOut: mockSignOut,
    },
  }),
}));

function makePlan(): WorkflowPlanDetail {
  return {
    workflow_id: "wf-sse-test-1",
    plan_version: "1.0",
    status: "planned",
    objective: "Calculate revenue for last 7 days",
    organization_id: "org-1",
    initiated_by: "user-1",
    authoritative_role: "ADMIN",
    permission_outcome: "allowed",
    requires_approval: false,
    approval_status: "not_required",
    risk_level: "low",
    steps: [
      {
        step_key: "b0_calc_revenue",
        step_index: 0,
        action_id: "calculate_revenue",
        action_name: "Calculate Revenue",
        description: "Compute revenue",
        depends_on: [],
        input_artifacts: [],
        output_artifacts: ["revenue_summary"],
        parameters: {},
        is_read_only: true,
        risk_level: "low",
        planning_status: "ready",
      },
    ],
    parallel_groups: [["b0_calc_revenue"]],
    cost_estimate: {
      estimated_db_round_trips: 1,
      original_action_count: 1,
      optimized_action_count: 1,
      eliminated_redundant_actions: 0,
      parallel_groups_count: 1,
    },
    presentation_views: ["revenue_summary"],
    diagnostics: {
      compiler_latency_ms: 1,
      planner_latency_ms: 1,
      total_latency_ms: 2,
      provider_model: "test",
      provider_calls: 1,
      input_tokens: 10,
      output_tokens: 10,
      optimization_notes: [],
    },
    normalized_intent: {
      schema_version: "1.0",
      intent_type: "REVENUE_ANALYSIS",
      sub_intents: [],
      primary_objective: "Calculate revenue for last 7 days",
      period_start: "2026-11-28T00:00:00Z",
      period_end: "2026-12-05T23:59:59Z",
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
    created_at: "2026-12-05T15:59:00Z",
  };
}

function makeSseStream(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder();
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
}

function renderWithQuery(plan: WorkflowPlanDetail) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <WorkflowPlanPreview plan={plan} />
    </QueryClientProvider>
  );
}

describe("WF-06 SSE execution reliability and duplicate execution prevention", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    mockSignOut.mockClear();
  });

  it("parses valid trailing buffered SSE events and releases stream reader", async () => {
    const body = makeSseStream([
      'event: workflow.started\ndata: {"sequence":1,"event_type":"workflow.started","workflow_id":"wf-sse-test-1","total_steps":1}\n\n',
      // Trailing event WITHOUT closing \n\n
      'event: workflow.execution_completed\ndata: {"sequence":2,"event_type":"workflow.execution_completed","workflow_id":"wf-sse-test-1","execution":{"workflow_id":"wf-sse-test-1","status":"completed","verification_status":"passed","steps":[]}}',
    ]);
    const origGetReader = body.getReader.bind(body);
    let released = false;
    vi.spyOn(body, "getReader").mockImplementation(() => {
      const reader = origGetReader();
      const origRelease = reader.releaseLock.bind(reader);
      reader.releaseLock = () => {
        released = true;
        origRelease();
      };
      return reader;
    });

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(body, { status: 200 }))
    );

    const events: string[] = [];
    const res = await intentsApi.streamExecuteWorkflow("wf-sse-test-1", {
      onEvent: (ev) => events.push(ev.event_type),
    });

    expect(events).toEqual(["workflow.started", "workflow.execution_completed"]);
    expect(res?.status).toBe("completed");
    expect(released).toBe(true);
  });

  it("throws ApiError on workflow.error without triggering a second executeWorkflow request", async () => {
    const streamSpy = vi
      .spyOn(intentsApi, "streamExecuteWorkflow")
      .mockRejectedValue(new ApiError("Lease conflict", 409, "EXECUTION_CONFLICT"));
    const execSpy = vi.spyOn(intentsApi, "executeWorkflow");

    renderWithQuery(makePlan());
    fireEvent.click(screen.getByRole("button", { name: /execute workflow/i }));

    await waitFor(() => {
      expect(screen.getByText(/Lease conflict/i)).toBeInTheDocument();
    });
    expect(streamSpy).toHaveBeenCalledTimes(1);
    expect(execSpy).not.toHaveBeenCalled();
  });

  it("does not trigger fallback execution on 401/403 responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(null, { status: 401 }))
    );

    await expect(
      intentsApi.streamExecuteWorkflow("wf-sse-test-1", { onEvent: () => {} })
    ).rejects.toThrow(/Session expired/i);
    expect(mockSignOut).toHaveBeenCalledTimes(1);

    const execSpy = vi.spyOn(intentsApi, "executeWorkflow");
    vi.spyOn(intentsApi, "streamExecuteWorkflow").mockRejectedValue(
      new ApiError("Forbidden", 403, "AUTHORIZATION_ERROR")
    );
    renderWithQuery(makePlan());
    fireEvent.click(screen.getByRole("button", { name: /execute workflow/i }));
    await waitFor(() => {
      expect(screen.getByText(/Forbidden/i)).toBeInTheDocument();
    });
    expect(execSpy).not.toHaveBeenCalled();
  });

  it("reconciles persisted execution state on transport drop instead of double-executing", async () => {
    vi.spyOn(intentsApi, "streamExecuteWorkflow").mockRejectedValue(
      new TypeError("network error")
    );
    const statusSpy = vi.spyOn(intentsApi, "getWorkflowExecution").mockResolvedValue({
      workflow_id: "wf-sse-test-1",
      status: "completed",
      approval_status: "not_required",
      verification_status: "passed",
      steps: [],
    } as never);
    const execSpy = vi.spyOn(intentsApi, "executeWorkflow");

    renderWithQuery(makePlan());
    fireEvent.click(screen.getByRole("button", { name: /execute workflow/i }));

    await waitFor(() => {
      expect(statusSpy).toHaveBeenCalled();
    });
    expect(execSpy).not.toHaveBeenCalled();
  });

  it("aborts in-flight SSE stream cleanly on component unmount", async () => {
    let capturedSignal: AbortSignal | undefined;
    vi.spyOn(intentsApi, "streamExecuteWorkflow").mockImplementation(
      (_id, opts) =>
        new Promise((_resolve, reject) => {
          capturedSignal = opts.signal;
          opts.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        })
    );

    const { unmount } = renderWithQuery(makePlan());
    fireEvent.click(screen.getByRole("button", { name: /execute workflow/i }));

    await waitFor(() => {
      expect(capturedSignal).toBeDefined();
    });
    expect(capturedSignal?.aborted).toBe(false);
    unmount();
    expect(capturedSignal?.aborted).toBe(true);
  });
});
