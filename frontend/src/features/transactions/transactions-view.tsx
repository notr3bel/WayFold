"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpDown, Search } from "lucide-react";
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
import { dateRangeParams, workspaceApi } from "@/services/workspace";

export function TransactionsView() {
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebounce(searchInput, 300);
  const [status, setStatus] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("");
  const [dateDays, setDateDays] = useState<string>("90");
  const [sortBy, setSortBy] = useState<"occurred_at" | "amount_cents">("occurred_at");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const range = dateDays ? dateRangeParams(Number(dateDays)) : {};

  const listQuery = useQuery({
    queryKey: [
      "transactions",
      page,
      debouncedSearch,
      status,
      paymentMethod,
      dateDays,
      sortBy,
      sortOrder,
    ],
    queryFn: () =>
      workspaceApi.listTransactions({
        page,
        page_size: 20,
        search: debouncedSearch || undefined,
        status: status || undefined,
        payment_method: paymentMethod || undefined,
        ...range,
        sort_by: sortBy,
        sort_order: sortOrder,
      }),
  });

  const detailQuery = useQuery({
    queryKey: ["transaction", selectedId],
    queryFn: () => workspaceApi.getTransaction(selectedId!),
    enabled: Boolean(selectedId),
  });

  function toggleSort(column: "occurred_at" | "amount_cents") {
    if (sortBy === column) {
      setSortOrder((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(column);
      setSortOrder("desc");
    }
    setPage(1);
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[#243337]">
          Transactions
        </h1>
        <p className="mt-1 text-sm text-[#65736F]">
          Inspect payment settlements, line items, gateway lifecycle events, and failure diagnostics.
        </p>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#65736F]"
              aria-hidden="true"
            />
            <Input
              value={searchInput}
              onChange={(e) => {
                setSearchInput(e.target.value);
                setPage(1);
              }}
              aria-label="Search transactions"
              placeholder="Search reference, customer, reason..."
              className="pl-9"
            />
          </div>

          <select
            aria-label="Filter by status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-[8px] border border-[#DDE2DC] bg-white px-3 text-sm text-[#243337]"
          >
            <option value="">All statuses</option>
            <option value="succeeded">Succeeded</option>
            <option value="failed">Failed</option>
            <option value="pending">Pending</option>
            <option value="refunded">Refunded</option>
          </select>

          <select
            aria-label="Filter by payment method"
            value={paymentMethod}
            onChange={(e) => {
              setPaymentMethod(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-[8px] border border-[#DDE2DC] bg-white px-3 text-sm text-[#243337]"
          >
            <option value="">All payment methods</option>
            <option value="corporate_card">Corporate Card</option>
            <option value="ach_transfer">ACH Transfer</option>
            <option value="wire_transfer">Wire Transfer</option>
            <option value="sepa_debit">SEPA Debit</option>
          </select>

          <select
            aria-label="Filter by date range"
            value={dateDays}
            onChange={(e) => {
              setDateDays(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-[8px] border border-[#DDE2DC] bg-white px-3 text-sm text-[#243337]"
          >
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
            <option value="">All time</option>
          </select>
        </div>
      </Card>

      {/* Table */}
      {listQuery.isError ? (
        <ErrorState
          message={listQuery.error.message}
          onRetry={() => listQuery.refetch()}
        />
      ) : (
        <Card>
          {listQuery.isLoading ? (
            <TableSkeleton rows={8} />
          ) : (listQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              title="No matching transactions"
              description="Try adjusting your search query, status filter, or date range."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-[#DDE2DC] bg-[#F5F4EF]/70 text-xs font-semibold uppercase tracking-wide text-[#65736F]">
                      <th className="px-5 py-3">Reference</th>
                      <th className="px-5 py-3">Customer</th>
                      <th className="px-5 py-3">Method / Gateway</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => toggleSort("amount_cents")}
                          className="inline-flex items-center gap-1 hover:text-[#243337]"
                        >
                          Amount
                          <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                      <th className="px-5 py-3 text-right">
                        <button
                          type="button"
                          onClick={() => toggleSort("occurred_at")}
                          className="inline-flex items-center gap-1 hover:text-[#243337]"
                        >
                          Occurred
                          <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#DDE2DC]">
                    {listQuery.data!.items.map((tx) => (
                      <tr
                        key={tx.id}
                        onClick={() => setSelectedId(tx.id)}
                        className="cursor-pointer hover:bg-[#E6EFED]/40"
                      >
                        <td className="px-5 py-3 font-mono text-xs font-medium text-[#173E43]">
                          {tx.reference}
                        </td>
                        <td className="px-5 py-3">
                          <div className="text-sm font-medium text-[#243337]">
                            {tx.customer_name}
                          </div>
                          <div className="text-xs text-[#65736F]">{tx.customer_email}</div>
                        </td>
                        <td className="px-5 py-3">
                          <div className="text-xs font-medium text-[#243337]">
                            {tx.payment_gateway}
                          </div>
                          <div className="font-mono text-[11px] text-[#65736F]">
                            {tx.payment_method}
                          </div>
                        </td>
                        <td className="px-5 py-3">
                          <StatusBadge status={tx.status} />
                          {tx.failure_code ? (
                            <p className="mt-1 font-mono text-[10px] text-[#B63E3E]">
                              {tx.failure_code}
                            </p>
                          ) : null}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs font-semibold text-[#243337]">
                          {formatCurrencyCents(tx.amount_cents, tx.currency)}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[#65736F]">
                          {formatUtcDateTime(tx.occurred_at)}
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
              />
            </>
          )}
        </Card>
      )}

      {/* Transaction Detail Dialog */}
      <Dialog
        open={Boolean(selectedId)}
        onClose={() => setSelectedId(null)}
        title={detailQuery.data?.reference ?? "Transaction Details"}
        subtitle={
          detailQuery.data
            ? `${detailQuery.data.payment_gateway} • ${detailQuery.data.payment_method}`
            : undefined
        }
      >
        {detailQuery.isLoading ? (
          <TableSkeleton rows={4} />
        ) : detailQuery.isError ? (
          <ErrorState message={detailQuery.error.message} />
        ) : detailQuery.data ? (
          <div className="space-y-5">
            <div className="grid grid-cols-2 gap-4 rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF] p-4 sm:grid-cols-3">
              <div>
                <p className="text-xs text-[#65736F]">Status</p>
                <div className="mt-1">
                  <StatusBadge status={detailQuery.data.status} />
                </div>
              </div>
              <div>
                <p className="text-xs text-[#65736F]">Amount</p>
                <p className="mt-1 font-mono text-sm font-semibold text-[#243337]">
                  {formatCurrencyCents(detailQuery.data.amount_cents, detailQuery.data.currency)}
                </p>
              </div>
              <div>
                <p className="text-xs text-[#65736F]">Customer</p>
                <p className="mt-1 text-sm font-medium text-[#243337]">
                  {detailQuery.data.customer_name}
                </p>
              </div>
            </div>

            {detailQuery.data.failure_reason ? (
              <div className="rounded-[8px] border border-[#B63E3E]/30 bg-[#B63E3E]/10 p-3 text-xs text-[#B63E3E]">
                <span className="font-mono font-semibold">
                  {detailQuery.data.failure_code}:
                </span>{" "}
                {detailQuery.data.failure_reason}
              </div>
            ) : null}

            <div>
              <h3 className="font-heading text-xs font-semibold uppercase tracking-wide text-[#65736F]">
                Line Items
              </h3>
              <div className="mt-2 divide-y divide-[#DDE2DC] rounded-[8px] border border-[#DDE2DC]">
                {detailQuery.data.items.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between px-3.5 py-2.5 text-xs"
                  >
                    <div>
                      <p className="font-medium text-[#243337]">{item.product_name}</p>
                      <p className="font-mono text-[11px] text-[#65736F]">
                        {item.product_sku} × {item.quantity}
                      </p>
                    </div>
                    <span className="font-mono font-semibold text-[#243337]">
                      {formatCurrencyCents(item.total_cents)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h3 className="font-heading text-xs font-semibold uppercase tracking-wide text-[#65736F]">
                Payment Lifecycle Events
              </h3>
              <div className="mt-2 space-y-2">
                {detailQuery.data.events.map((ev) => (
                  <div
                    key={ev.id}
                    className="rounded-[8px] border border-[#DDE2DC] bg-white p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-[#173E43]">
                        {ev.event_type}
                      </span>
                      <span className="font-mono text-[11px] text-[#65736F]">
                        {ev.latency_ms !== null ? `${ev.latency_ms}ms • ` : ""}
                        {formatUtcDateTime(ev.occurred_at)}
                      </span>
                    </div>
                    <p className="mt-1 text-[#243337]">{ev.message}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
