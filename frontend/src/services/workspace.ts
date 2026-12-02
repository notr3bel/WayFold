import { apiDownloadCsv, apiFetch } from "@/services/api-client";
import type {
  CustomerDetail,
  CustomerListItem,
  DashboardSummary,
  OperationalAlert,
  PaginatedResponse,
  ProductDetail,
  ProductListItem,
  RecentTransactionItem,
  ReportRecord,
  ReportSummary,
  RevenueTrendPoint,
  StatusDistributionItem,
  TransactionDetail,
  TransactionListItem,
  UserContext,
} from "@/types/api";

export function dateRangeParams(days: number): { start_date: string; end_date: string } {
  const end = new Date();
  const start = new Date(end.getTime() - days * 24 * 60 * 60 * 1000);
  return {
    start_date: start.toISOString(),
    end_date: end.toISOString(),
  };
}

export const workspaceApi = {
  getMe: () => apiFetch<UserContext>("/auth/me"),

  getDashboardSummary: (days: number) =>
    apiFetch<DashboardSummary>("/dashboard/summary", { params: dateRangeParams(days) }),

  getRevenueTrends: (days: number) =>
    apiFetch<RevenueTrendPoint[]>("/dashboard/revenue-trends", { params: dateRangeParams(days) }),

  getStatusDistribution: (days: number) =>
    apiFetch<StatusDistributionItem[]>("/dashboard/status-distribution", {
      params: dateRangeParams(days),
    }),

  getRecentTransactions: (limit = 8) =>
    apiFetch<RecentTransactionItem[]>("/dashboard/recent-transactions", { params: { limit } }),

  getOperationalAlerts: (days: number) =>
    apiFetch<OperationalAlert[]>("/dashboard/alerts", { params: dateRangeParams(days) }),

  listTransactions: (params: {
    page: number;
    page_size: number;
    search?: string;
    status?: string;
    payment_method?: string;
    start_date?: string;
    end_date?: string;
    sort_by?: string;
    sort_order?: string;
  }) => apiFetch<PaginatedResponse<TransactionListItem>>("/transactions", { params }),

  getTransaction: (id: string) => apiFetch<TransactionDetail>(`/transactions/${id}`),

  listCustomers: (params: { page: number; page_size: number; search?: string; status?: string }) =>
    apiFetch<PaginatedResponse<CustomerListItem>>("/customers", { params }),

  getCustomer: (id: string) => apiFetch<CustomerDetail>(`/customers/${id}`),

  listProducts: (params: {
    page: number;
    page_size: number;
    search?: string;
    category?: string;
  }) => apiFetch<PaginatedResponse<ProductListItem>>("/products", { params }),

  getProduct: (id: string) => apiFetch<ProductDetail>(`/products/${id}`),

  getReportSummary: (days: number) =>
    apiFetch<ReportSummary>("/reports/summary", { params: dateRangeParams(days) }),

  listReports: () => apiFetch<ReportRecord[]>("/reports"),

  generateReport: (payload: {
    title: string;
    report_type: "revenue_summary" | "transaction_ledger" | "gateway_health";
    start_date?: string;
    end_date?: string;
  }) =>
    apiFetch<ReportRecord>("/reports", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  exportReportsCsv: (days: number) =>
    apiDownloadCsv("/reports/export.csv", dateRangeParams(days)),
};
