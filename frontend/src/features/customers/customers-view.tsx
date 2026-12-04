"use client";

import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useState } from "react";

import {
  EmptyState,
  ErrorState,
  PaginationBar,
  TableSkeleton,
} from "@/components/shared/state-views";
import { StatusBadge } from "@/components/shared/status-badge";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { useDebounce } from "@/hooks/use-debounce";
import { formatCurrencyCents, formatUtcDateTime } from "@/lib/format";
import { QUERY_STALE_TIMES, sameFilterPlaceholderData } from "@/lib/query-policies";
import { workspaceApi } from "@/services/workspace";

export function CustomersView() {
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebounce(searchInput, 300);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["customers", page, debouncedSearch],
    queryFn: () =>
      workspaceApi.listCustomers({
        page,
        page_size: 20,
        search: debouncedSearch || undefined,
      }),
    staleTime: QUERY_STALE_TIMES.customers,
    placeholderData: (prevData, prevQuery) =>
      sameFilterPlaceholderData(prevData, prevQuery, ["customers", debouncedSearch]),
  });

  const detailQuery = useQuery({
    queryKey: ["customer", selectedId],
    queryFn: () => workspaceApi.getCustomer(selectedId!),
    enabled: Boolean(selectedId),
    staleTime: QUERY_STALE_TIMES.customers,
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
          Customers
        </h1>
        <p className="mt-1 text-sm text-[var(--wf-text-muted)]">
          Enterprise accounts, lifetime spend, and customer-level transaction history.
        </p>
      </div>

      <Card className="p-4">
        <div className="relative max-w-md">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--wf-text-muted)]"
            aria-hidden="true"
          />
          <Input
            value={searchInput}
            onChange={(e) => {
              setSearchInput(e.target.value);
              setPage(1);
            }}
            aria-label="Search customers"
            placeholder="Search by name, email, or company..."
            className="pl-9"
          />
        </div>
      </Card>

      {listQuery.isError ? (
        <ErrorState message={listQuery.error.message} onRetry={() => listQuery.refetch()} />
      ) : (
        <Card>
          {listQuery.isLoading ? (
            <TableSkeleton rows={8} />
          ) : (listQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              title="No customers found"
              description="Try refining your search terms."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="wf-table w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/70 text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                      <th className="px-5 py-3">Customer</th>
                      <th className="px-5 py-3">Company / Segment</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Orders</th>
                      <th className="px-5 py-3 text-right">Total Spend</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--wf-border)]">
                    {listQuery.data!.items.map((c) => (
                      <tr
                        key={c.id}
                        onClick={() => {
                          if (!listQuery.isPlaceholderData) setSelectedId(c.id);
                        }}
                        className={
                          listQuery.isPlaceholderData
                            ? "cursor-wait opacity-60"
                            : "cursor-pointer hover:bg-[var(--wf-selected)]/40"
                        }
                      >
                        <td className="px-5 py-3">
                          <div className="font-medium text-[var(--wf-text)]">{c.name}</div>
                          <div className="font-mono text-xs text-[var(--wf-text-muted)]">{c.email}</div>
                        </td>
                        <td className="px-5 py-3">
                          <div className="text-xs font-medium text-[var(--wf-text)]">
                            {c.company ?? "—"}
                          </div>
                          <div className="text-[11px] uppercase text-[var(--wf-text-muted)]">
                            {c.segment} • {c.country}
                          </div>
                        </td>
                        <td className="px-5 py-3">
                          <StatusBadge status={c.status} />
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text)]">
                          {c.transaction_count}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs font-semibold text-[var(--wf-text)]">
                          {formatCurrencyCents(c.total_spent_cents)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <PaginationBar
                page={listQuery.data!.pagination.page}
                totalPages={listQuery.data!.pagination.total_pages}
                totalItems={listQuery.data!.pagination.total_items}
                onPageChange={setPage}
                isUpdating={listQuery.isPlaceholderData}
              />
            </>
          )}
        </Card>
      )}

      <Dialog
        open={Boolean(selectedId)}
        onClose={() => setSelectedId(null)}
        title={detailQuery.data?.name ?? "Customer Profile"}
        subtitle={detailQuery.data?.email}
      >
        {detailQuery.isLoading ? (
          <TableSkeleton rows={4} />
        ) : detailQuery.isError ? (
          <ErrorState message={detailQuery.error.message} />
        ) : detailQuery.data ? (
          <div className="space-y-5">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <StatTile
                label="Lifetime Spend"
                value={formatCurrencyCents(detailQuery.data.stats.total_spent_cents)}
              />
              <StatTile
                label="Average Order"
                value={formatCurrencyCents(detailQuery.data.stats.average_order_cents)}
              />
              <StatTile
                label="Succeeded"
                value={String(detailQuery.data.stats.succeeded_transactions)}
              />
              <StatTile
                label="Failed"
                value={String(detailQuery.data.stats.failed_transactions)}
              />
            </div>

            <div>
              <h3 className="font-heading text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                Recent Purchase History
              </h3>
              <div className="mt-2 divide-y divide-[var(--wf-border)] rounded-[8px] border border-[var(--wf-border)]">
                {detailQuery.data.recent_transactions.length === 0 ? (
                  <p className="p-4 text-center text-xs text-[var(--wf-text-muted)]">
                    No transactions recorded for this customer.
                  </p>
                ) : (
                  detailQuery.data.recent_transactions.map((tx) => (
                    <div
                      key={tx.id}
                      className="flex items-center justify-between px-3.5 py-2.5 text-xs"
                    >
                      <div>
                        <p className="font-mono font-medium text-[var(--wf-primary)]">{tx.reference}</p>
                        <p className="text-[11px] text-[var(--wf-text-muted)]">
                          {tx.payment_gateway} • {formatUtcDateTime(tx.occurred_at)}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <StatusBadge status={tx.status} />
                        <span className="font-mono font-semibold text-[var(--wf-text)]">
                          {formatCurrencyCents(tx.amount_cents, tx.currency)}
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}

function StatTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
      <p className="text-[11px] text-[var(--wf-text-muted)]">{label}</p>
      <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-text)]">{value}</p>
    </div>
  );
}
