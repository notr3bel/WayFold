/**
 * Centralized TanStack Query freshness policies (ms).
 * Security-sensitive, role-dependent, and active workflow queries remain at
 * the conservative 30s fallback or explicit short-lived polling.
 */
export const QUERY_STALE_TIMES = {
  /** Static benchmark evidence JSON packaged with the backend */
  impactEvidence: 600_000,
  /** Environment-level static capability metadata */
  staticCapabilities: 300_000,
  /** Catalog & customer directory views */
  products: 120_000,
  customers: 120_000,
  /** Operational transaction ledgers & dashboard summaries/charts */
  transactions: 60_000,
  dashboardSummary: 60_000,
  /** Role-dependent, security-sensitive, and near-real-time views */
  studioMetadata: 30_000,
  reports: 30_000,
  authMe: 30_000,
  dashboardAlerts: 30_000,
  auditLogs: 30_000,
  workflows: 30_000,
} as const;

/**
 * Preserve previous page rows ONLY during same-scope pagination (where the
 * query key's resource prefix and all filter/sort segments match, and only
 * the `page` index at `key[1]` changed). Never reuses rows across filter
 * changes or across cleared session caches.
 */
export function sameFilterPlaceholderData<T>(
  previousData: T | undefined,
  previousQuery: { readonly queryKey: readonly unknown[] } | undefined,
  currentFilterSignature: readonly unknown[]
): T | undefined {
  if (!previousData || !previousQuery) return undefined;
  const prevKey = previousQuery.queryKey;
  // Expected key layout: [resource, page, ...filterSegments]
  if (prevKey.length < 2) return undefined;
  const prevFilterSignature = [prevKey[0], ...prevKey.slice(2)];
  if (prevFilterSignature.length !== currentFilterSignature.length) return undefined;
  for (let i = 0; i < currentFilterSignature.length; i += 1) {
    if (prevFilterSignature[i] !== currentFilterSignature[i]) {
      return undefined;
    }
  }
  return previousData;
}
