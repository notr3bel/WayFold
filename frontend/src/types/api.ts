export type OrgRole = "ADMIN" | "OPERATOR" | "ANALYST" | "VIEWER";

export interface OrganizationInfo {
  id: string;
  name: string;
  slug: string;
}

export interface UserContext {
  user_id: string;
  email: string;
  full_name: string | null;
  role: OrgRole;
  organization: OrganizationInfo;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  pagination: PaginationMeta;
}

export interface DashboardSummary {
  total_revenue_cents: number;
  total_transactions: number;
  succeeded_transactions: number;
  failed_transactions: number;
  pending_transactions: number;
  refunded_transactions: number;
  success_rate_bps: number;
  active_customers: number;
  currency: string;
  period_start: string;
  period_end: string;
}

export interface RevenueTrendPoint {
  bucket_date: string;
  revenue_cents: number;
  transaction_count: number;
  failed_count: number;
}

export interface StatusDistributionItem {
  status: string;
  count: number;
  amount_cents: number;
}

export interface OperationalAlert {
  id: string;
  severity: "critical" | "warning" | string;
  title: string;
  description: string;
  gateway: string | null;
  affected_count: number;
}

export interface RecentTransactionItem {
  id: string;
  reference: string;
  customer_id: string;
  customer_name: string;
  status: "succeeded" | "failed" | "pending" | "refunded" | string;
  amount_cents: number;
  currency: string;
  payment_method: string;
  payment_gateway: string;
  occurred_at: string;
}

export interface TransactionListItem {
  id: string;
  reference: string;
  customer_id: string;
  customer_name: string;
  customer_email: string;
  status: "succeeded" | "failed" | "pending" | "refunded" | string;
  amount_cents: number;
  currency: string;
  payment_method: string;
  payment_gateway: string;
  failure_code: string | null;
  failure_reason: string | null;
  occurred_at: string;
}

export interface TransactionItemDetail {
  id: string;
  product_id: string;
  product_sku: string;
  product_name: string;
  quantity: number;
  unit_price_cents: number;
  total_cents: number;
}

export interface TransactionEventDetail {
  id: string;
  event_type: string;
  status: string;
  gateway: string;
  latency_ms: number | null;
  message: string;
  metadata_json: Record<string, unknown> | null;
  occurred_at: string;
}

export interface TransactionDetail extends TransactionListItem {
  items: TransactionItemDetail[];
  events: TransactionEventDetail[];
}

export interface CustomerListItem {
  id: string;
  name: string;
  email: string;
  company: string | null;
  segment: string;
  country: string;
  status: string;
  transaction_count: number;
  total_spent_cents: number;
  last_transaction_at: string | null;
  created_at: string;
}

export interface CustomerDetail {
  id: string;
  name: string;
  email: string;
  company: string | null;
  segment: string;
  country: string;
  status: string;
  created_at: string;
  stats: {
    total_transactions: number;
    succeeded_transactions: number;
    failed_transactions: number;
    total_spent_cents: number;
    average_order_cents: number;
    currency: string;
  };
  recent_transactions: Array<{
    id: string;
    reference: string;
    status: string;
    amount_cents: number;
    currency: string;
    payment_method: string;
    payment_gateway: string;
    occurred_at: string;
  }>;
}

export interface ProductListItem {
  id: string;
  sku: string;
  name: string;
  category: string;
  unit_price_cents: number;
  currency: string;
  is_active: boolean;
  units_sold: number;
  revenue_cents: number;
  created_at: string;
}

export interface ProductDetail {
  id: string;
  sku: string;
  name: string;
  category: string;
  description: string | null;
  unit_price_cents: number;
  currency: string;
  is_active: boolean;
  created_at: string;
  performance: {
    total_orders: number;
    units_sold: number;
    revenue_cents: number;
    refunded_units: number;
    currency: string;
  };
}

export interface ReportSummary {
  period_start: string;
  period_end: string;
  total_revenue_cents: number;
  refunded_cents: number;
  net_revenue_cents: number;
  total_transactions: number;
  success_rate_bps: number;
  by_gateway: Array<{
    payment_gateway: string;
    total_transactions: number;
    succeeded_transactions: number;
    failed_transactions: number;
    revenue_cents: number;
  }>;
  by_payment_method: Array<{
    payment_method: string;
    total_transactions: number;
    revenue_cents: number;
  }>;
}

export interface ReportRecord {
  id: string;
  title: string;
  report_type: string;
  period_start: string;
  period_end: string;
  summary_json: Record<string, unknown>;
  created_at: string;
}
