import { createClient } from "@/lib/supabase/client";
import { API_BASE, ApiError, apiFetch, getAccessToken } from "@/services/api-client";
import type { PaginatedResponse } from "@/types/api";
import type {
  AdaptiveWorkspaceResponse,
  AuditLogItem,
  AuditLogListResponse,
  DemoFaultCapabilities,
  DemoFaultConfig,
  ImpactEvidenceResponse,
  IntelligenceStudioMetadataResponse,
  IntentPlanResponse,
  WorkflowApprovalResponse,
  WorkflowCancelResponse,
  WorkflowExecutionEvent,
  WorkflowExecutionResponse,
  WorkflowInsightsResponse,
  WorkflowListItem,
  WorkflowPlanDetail,
} from "@/types/intent";

export const intentsApi = {
  plan: (objective: string, signal?: AbortSignal, sourceWorkflowId?: string | null) =>
    apiFetch<IntentPlanResponse>("/intents/plan", {
      method: "POST",
      body: JSON.stringify({
        objective,
        ...(sourceWorkflowId ? { source_workflow_id: sourceWorkflowId } : {}),
      }),
      signal,
    }),

  clarify: (clarification_token: string, selected_value: string, signal?: AbortSignal) =>
    apiFetch<IntentPlanResponse>("/intents/clarify", {
      method: "POST",
      body: JSON.stringify({ clarification_token, selected_value }),
      signal,
    }),

  listWorkflows: (params: {
    page: number;
    page_size: number;
    search?: string;
    status?: string;
  }) => apiFetch<PaginatedResponse<WorkflowListItem>>("/workflows", { params }),

  getWorkflow: (id: string) => apiFetch<WorkflowPlanDetail>(`/workflows/${id}`),

  cancelWorkflow: (id: string) =>
    apiFetch<WorkflowCancelResponse>(`/workflows/${id}/cancel`, {
      method: "POST",
    }),

  approveWorkflow: (id: string, note?: string) =>
    apiFetch<WorkflowApprovalResponse>(`/workflows/${id}/approve`, {
      method: "POST",
      body: JSON.stringify({ note: note ?? null }),
    }),

  rejectWorkflow: (id: string, reason?: string) =>
    apiFetch<WorkflowApprovalResponse>(`/workflows/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason: reason ?? null }),
    }),

  executeWorkflow: (
    id: string,
    idempotency_key?: string,
    demo_fault_injection?: DemoFaultConfig | null
  ) =>
    apiFetch<WorkflowExecutionResponse>(`/workflows/${id}/execute`, {
      method: "POST",
      body: JSON.stringify({
        idempotency_key: idempotency_key ?? null,
        demo_fault_injection: demo_fault_injection ?? null,
      }),
    }),

  resumeWorkflow: (id: string, demo_fault_injection?: DemoFaultConfig | null) =>
    apiFetch<WorkflowExecutionResponse>(`/workflows/${id}/resume`, {
      method: "POST",
      body: JSON.stringify({
        demo_fault_injection: demo_fault_injection ?? null,
      }),
    }),

  getDemoFaultCapabilities: () =>
    apiFetch<DemoFaultCapabilities>("/workflows/capabilities/demo-faults"),

  getStudioMetadata: () =>
    apiFetch<IntelligenceStudioMetadataResponse>("/intents/studio-metadata"),

  getImpactEvidence: () =>
    apiFetch<ImpactEvidenceResponse>("/intents/impact-evidence"),

  getWorkflowAudit: (id: string) => apiFetch<AuditLogItem[]>(`/workflows/${id}/audit`),

  getWorkflowInsights: () =>
    apiFetch<WorkflowInsightsResponse>("/workflows/insights/summary"),

  listAuditLogs: (params: {
    page: number;
    page_size: number;
    action?: string;
    outcome?: string;
    workflow_id?: string;
  }) => apiFetch<AuditLogListResponse>("/audit-logs", { params }),

  getAuditLog: (id: string) => apiFetch<AuditLogItem>(`/audit-logs/${id}`),

  getWorkflowExecution: (id: string) =>
    apiFetch<WorkflowExecutionResponse>(`/workflows/${id}/execution`),

  getWorkflowResults: (id: string) =>
    apiFetch<WorkflowExecutionResponse>(`/workflows/${id}/results`),

  getWorkflowWorkspace: (id: string) =>
    apiFetch<AdaptiveWorkspaceResponse>(`/workflows/${id}/workspace`),

  streamExecuteWorkflow: async (
    id: string,
    options: {
      idempotency_key?: string;
      demo_fault_injection?: DemoFaultConfig | null;
      onEvent: (event: WorkflowExecutionEvent) => void;
      signal?: AbortSignal;
    }
  ): Promise<WorkflowExecutionResponse | null> => {
    const token = await getAccessToken();
    const response = await fetch(`${API_BASE}/api/v1/workflows/${id}/execute/stream`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idempotency_key: options.idempotency_key ?? null,
        demo_fault_injection: options.demo_fault_injection ?? null,
      }),
      signal: options.signal,
    });

    if (response.status === 401) {
      const supabase = createClient();
      await supabase.auth.signOut();
      if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
        window.location.assign("/login?reason=session_expired");
      }
      throw new ApiError("Session expired. Please sign in again.", 401, "authentication_error");
    }

    if (!response.ok) {
      throw new ApiError(
        `Execution stream failed (${response.status})`,
        response.status,
        "stream_error"
      );
    }
    if (!response.body) {
      return null;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    const seenSeq = new Set<number>();
    let finalExecution: WorkflowExecutionResponse | null = null;

    const processFrame = (frame: string) => {
      const dataLines = frame
        .split("\n")
        .filter((l) => l.startsWith("data:"))
        .map((l) => l.slice(5).trim());
      if (dataLines.length === 0) return;
      try {
        const parsed = JSON.parse(dataLines.join("\n")) as WorkflowExecutionEvent;
        if (typeof parsed.sequence === "number" && seenSeq.has(parsed.sequence)) {
          return;
        }
        if (typeof parsed.sequence === "number") {
          seenSeq.add(parsed.sequence);
        }
        if (parsed.event_type === "workflow.error") {
          throw new ApiError(
            parsed.error_message ?? "Workflow execution failed.",
            409,
            parsed.error_code ?? "EXECUTION_ERROR"
          );
        }
        options.onEvent(parsed);
        if (parsed.execution) {
          finalExecution = parsed.execution;
        }
      } catch (err) {
        if (err instanceof ApiError) throw err;
      }
    };

    try {
      while (true) {
        const { value, done } = await reader.read();
        if (done) {
          buffer += decoder.decode();
          if (buffer.trim()) {
            processFrame(buffer);
          }
          break;
        }
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";
        for (const frame of frames) {
          processFrame(frame);
        }
      }
    } finally {
      try {
        reader.releaseLock();
      } catch {
        // Ignore if stream is already closed/errored
      }
    }
    return finalExecution;
  },
};
