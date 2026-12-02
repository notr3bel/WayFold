"use client";

import { AlertTriangle, ChevronLeft, ChevronRight, Inbox } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

export function ErrorState({
  title = "Unable to load data",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="border-[#B63E3E]/30 bg-white">
      <CardContent className="flex flex-col items-start gap-3 py-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <AlertTriangle
            className="mt-0.5 h-5 w-5 shrink-0 text-[#B63E3E]"
            aria-hidden="true"
          />
          <div>
            <h3 className="font-heading text-sm font-semibold text-[#243337]">{title}</h3>
            <p className="mt-0.5 text-sm text-[#65736F]">{message}</p>
          </div>
        </div>
        {onRetry ? (
          <Button variant="secondary" size="sm" onClick={onRetry}>
            Retry
          </Button>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  badge,
}: {
  title: string;
  description: string;
  badge?: string;
}) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center justify-center py-12 text-center">
        <div className="flex h-11 w-11 items-center justify-center rounded-[10px] border border-[#DDE2DC] bg-[#F5F4EF] text-[#173E43]">
          <Inbox className="h-5 w-5" aria-hidden="true" />
        </div>
        {badge ? (
          <span className="mt-3 rounded-[6px] border border-[#C36C48]/30 bg-[#C36C48]/10 px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#C36C48]">
            {badge}
          </span>
        ) : null}
        <h3 className="mt-3 font-heading text-base font-semibold text-[#243337]">{title}</h3>
        <p className="mt-1 max-w-md text-sm text-[#65736F]">{description}</p>
      </CardContent>
    </Card>
  );
}

export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div className="space-y-2.5 p-5">
      {Array.from({ length: rows }).map((_, i) => (
        <Skeleton key={i} className="h-10 w-full" />
      ))}
    </div>
  );
}

export function PaginationBar({
  page,
  totalPages,
  totalItems,
  onPageChange,
}: {
  page: number;
  totalPages: number;
  totalItems: number;
  onPageChange: (nextPage: number) => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#DDE2DC] px-5 py-3 text-xs text-[#65736F]">
      <span>
        Page <strong className="text-[#243337]">{page}</strong> of{" "}
        <strong className="text-[#243337]">{Math.max(totalPages, 1)}</strong> ({totalItems.toLocaleString()} records)
      </span>
      <div className="flex items-center gap-2">
        <Button
          variant="secondary"
          size="sm"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-3.5 w-3.5" />
          Previous
        </Button>
        <Button
          variant="secondary"
          size="sm"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          aria-label="Next page"
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" />
        </Button>
      </div>
    </div>
  );
}
