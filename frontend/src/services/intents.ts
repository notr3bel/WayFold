import { apiFetch } from "@/services/api-client";
import type { PaginatedResponse } from "@/types/api";
import type {
  IntentPlanResponse,
  WorkflowCancelResponse,
  WorkflowListItem,
  WorkflowPlanDetail,
} from "@/types/intent";

export const intentsApi = {
  plan: (objective: string, signal?: AbortSignal) =>
    apiFetch<IntentPlanResponse>("/intents/plan", {
      method: "POST",
      body: JSON.stringify({ objective }),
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
};
