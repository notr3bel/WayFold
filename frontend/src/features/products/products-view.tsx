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
import { formatCurrencyCents } from "@/lib/format";
import { QUERY_STALE_TIMES, sameFilterPlaceholderData } from "@/lib/query-policies";
import { workspaceApi } from "@/services/workspace";

const CATEGORIES = [
  "Compute & Cloud",
  "Security & Compliance",
  "Data & Analytics",
  "Developer Tooling",
  "Support & SLA",
];

export function ProductsView() {
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebounce(searchInput, 300);
  const [category, setCategory] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["products", page, debouncedSearch, category],
    queryFn: () =>
      workspaceApi.listProducts({
        page,
        page_size: 20,
        search: debouncedSearch || undefined,
        category: category || undefined,
      }),
    staleTime: QUERY_STALE_TIMES.products,
    placeholderData: (prevData, prevQuery) =>
      sameFilterPlaceholderData(prevData, prevQuery, ["products", debouncedSearch, category]),
  });

  const detailQuery = useQuery({
    queryKey: ["product", selectedId],
    queryFn: () => workspaceApi.getProduct(selectedId!),
    enabled: Boolean(selectedId),
    staleTime: QUERY_STALE_TIMES.products,
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
          Products
        </h1>
        <p className="mt-1 text-sm text-[var(--wf-text-muted)]">
          Catalog SKUs, pricing tiers, and sales performance derived from settled orders.
        </p>
      </div>

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-2xl">
          <div className="relative">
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
              aria-label="Search products"
              placeholder="Search SKU or product name..."
              className="pl-9"
            />
          </div>

          <select
            aria-label="Filter by category"
            value={category}
            onChange={(e) => {
              setCategory(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 text-sm text-[var(--wf-text)]"
          >
            <option value="">All categories</option>
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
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
              title="No products found"
              description="Try adjusting your category filter or search query."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="wf-table w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/70 text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                      <th className="px-5 py-3">SKU</th>
                      <th className="px-5 py-3">Product</th>
                      <th className="px-5 py-3">Category</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Unit Price</th>
                      <th className="px-5 py-3 text-right">Units Sold</th>
                      <th className="px-5 py-3 text-right">Revenue</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--wf-border)]">
                    {listQuery.data!.items.map((p) => (
                      <tr
                        key={p.id}
                        onClick={() => {
                          if (!listQuery.isPlaceholderData) setSelectedId(p.id);
                        }}
                        className={
                          listQuery.isPlaceholderData
                            ? "cursor-wait opacity-60"
                            : "cursor-pointer hover:bg-[var(--wf-selected)]/40"
                        }
                      >
                        <td className="px-5 py-3 font-mono text-xs font-medium text-[var(--wf-primary)]">
                          {p.sku}
                        </td>
                        <td className="px-5 py-3 font-medium text-[var(--wf-text)]">{p.name}</td>
                        <td className="px-5 py-3 text-xs text-[var(--wf-text-muted)]">{p.category}</td>
                        <td className="px-5 py-3">
                          <StatusBadge status={p.is_active ? "active" : "inactive"} />
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text)]">
                          {formatCurrencyCents(p.unit_price_cents, p.currency)}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text)]">
                          {p.units_sold.toLocaleString()}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs font-semibold text-[var(--wf-text)]">
                          {formatCurrencyCents(p.revenue_cents, p.currency)}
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
        title={detailQuery.data?.name ?? "Product Performance"}
        subtitle={detailQuery.data?.sku}
      >
        {detailQuery.isLoading ? (
          <TableSkeleton rows={4} />
        ) : detailQuery.isError ? (
          <ErrorState message={detailQuery.error.message} />
        ) : detailQuery.data ? (
          <div className="space-y-4">
            <p className="text-sm text-[var(--wf-text-muted)]">
              {detailQuery.data.description ?? "No description available."}
            </p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                <p className="text-[11px] text-[var(--wf-text-muted)]">Unit Price</p>
                <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-text)]">
                  {formatCurrencyCents(
                    detailQuery.data.unit_price_cents,
                    detailQuery.data.currency
                  )}
                </p>
              </div>
              <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                <p className="text-[11px] text-[var(--wf-text-muted)]">Total Orders</p>
                <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-text)]">
                  {detailQuery.data.performance.total_orders.toLocaleString()}
                </p>
              </div>
              <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                <p className="text-[11px] text-[var(--wf-text-muted)]">Units Sold</p>
                <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-text)]">
                  {detailQuery.data.performance.units_sold.toLocaleString()}
                </p>
              </div>
              <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-3">
                <p className="text-[11px] text-[var(--wf-text-muted)]">Gross Revenue</p>
                <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-primary)]">
                  {formatCurrencyCents(
                    detailQuery.data.performance.revenue_cents,
                    detailQuery.data.performance.currency
                  )}
                </p>
              </div>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
