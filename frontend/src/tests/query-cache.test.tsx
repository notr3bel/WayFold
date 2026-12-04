import { QueryClient, useQueryClient } from "@tanstack/react-query";
import { act, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { Providers } from "@/components/shared/providers";
import { PaginationBar } from "@/components/shared/state-views";
import { QUERY_STALE_TIMES, sameFilterPlaceholderData } from "@/lib/query-policies";

type AuthCallback = (event: string, session: { user?: { id: string } } | null) => void;
let authStateCallback: AuthCallback | null = null;

vi.mock("@/lib/supabase/client", () => ({
  isSupabaseConfigured: () => true,
  createClient: () => ({
    auth: {
      onAuthStateChange: (cb: AuthCallback) => {
        authStateCallback = cb;
        return {
          data: {
            subscription: {
              unsubscribe: vi.fn(),
            },
          },
        };
      },
    },
  }),
}));

function makeFakeQuery(key: readonly unknown[]): { readonly queryKey: readonly unknown[] } {
  return { queryKey: key };
}

describe("Query freshness policies & safe previous-data preservation", () => {
  beforeEach(() => {
    authStateCallback = null;
  });

  it("enforces bounded freshness policies and keeps role/security queries conservative", () => {
    expect(QUERY_STALE_TIMES.impactEvidence).toBe(600_000);
    expect(QUERY_STALE_TIMES.staticCapabilities).toBe(300_000);
    expect(QUERY_STALE_TIMES.products).toBe(120_000);
    expect(QUERY_STALE_TIMES.customers).toBe(120_000);
    expect(QUERY_STALE_TIMES.transactions).toBe(60_000);
    expect(QUERY_STALE_TIMES.dashboardSummary).toBe(60_000);
    // Role-dependent & security-sensitive queries must stay <= 30s
    expect(QUERY_STALE_TIMES.studioMetadata).toBe(30_000);
    expect(QUERY_STALE_TIMES.authMe).toBe(30_000);
    expect(QUERY_STALE_TIMES.reports).toBe(30_000);
    expect(QUERY_STALE_TIMES.dashboardAlerts).toBe(30_000);
    expect(QUERY_STALE_TIMES.auditLogs).toBe(30_000);
    expect(QUERY_STALE_TIMES.workflows).toBe(30_000);
  });

  it("preserves previous rows on same-scope pagination and clears on filter changes", () => {
    const prevRows = { items: [{ id: "tx-1" }] };
    const prevQuery = makeFakeQuery(["transactions", 1, "", "failed", "card", "90", "occurred_at", "desc"]);

    // Page 1 -> Page 2 with identical filters preserves previous data
    expect(
      sameFilterPlaceholderData(prevRows, prevQuery, [
        "transactions",
        "",
        "failed",
        "card",
        "90",
        "occurred_at",
        "desc",
      ])
    ).toBe(prevRows);

    // Filter change (status changed to "succeeded") must NOT reuse previous rows
    expect(
      sameFilterPlaceholderData(prevRows, prevQuery, [
        "transactions",
        "",
        "succeeded",
        "card",
        "90",
        "occurred_at",
        "desc",
      ])
    ).toBeUndefined();

    // Search change must NOT reuse previous rows
    expect(
      sameFilterPlaceholderData(prevRows, prevQuery, [
        "transactions",
        "paypulse",
        "failed",
        "card",
        "90",
        "occurred_at",
        "desc",
      ])
    ).toBeUndefined();

    // Missing previous query/data returns undefined
    expect(sameFilterPlaceholderData(undefined, prevQuery, ["transactions"])).toBeUndefined();
    expect(sameFilterPlaceholderData(prevRows, undefined, ["transactions"])).toBeUndefined();
  });

  it("renders background updating indicator and disables pagination while placeholder data is shown", () => {
    const onPageChange = vi.fn();
    const { rerender } = render(
      <PaginationBar
        page={2}
        totalPages={5}
        totalItems={100}
        onPageChange={onPageChange}
        isUpdating={true}
      />
    );

    expect(screen.getByRole("status")).toHaveTextContent("Updating…");
    expect(screen.getByRole("button", { name: "Previous page" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Next page" })).toBeDisabled();

    rerender(
      <PaginationBar
        page={2}
        totalPages={5}
        totalItems={100}
        onPageChange={onPageChange}
        isUpdating={false}
      />
    );
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous page" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Next page" })).toBeEnabled();
  });

  it("clears QueryClient and cancels in-flight queries on sign-out and user identity switch", () => {
    let capturedClient: QueryClient | null = null;
    function Probe() {
      capturedClient = useQueryClient();
      return <span>probe</span>;
    }

    render(
      <Providers>
        <Probe />
      </Providers>
    );

    expect(capturedClient).not.toBeNull();
    expect(authStateCallback).not.toBeNull();

    const clearSpy = vi.spyOn(capturedClient!, "clear");
    const cancelSpy = vi.spyOn(capturedClient!, "cancelQueries");

    // Sign in as ADMIN user A
    act(() => {
      authStateCallback!("SIGNED_IN", { user: { id: "user-admin-a" } });
    });
    capturedClient!.setQueryData(["products", 1, "", ""], { items: [{ id: "p-1" }] });
    expect(capturedClient!.getQueryData(["products", 1, "", ""])).toBeDefined();

    // Switch directly to VIEWER user B -> must cancel & clear
    act(() => {
      authStateCallback!("SIGNED_IN", { user: { id: "user-viewer-b" } });
    });
    expect(cancelSpy).toHaveBeenCalled();
    expect(clearSpy).toHaveBeenCalled();
    expect(capturedClient!.getQueryData(["products", 1, "", ""])).toBeUndefined();

    // Sign out -> must cancel & clear again
    capturedClient!.setQueryData(["customers", 1, ""], { items: [{ id: "c-1" }] });
    act(() => {
      authStateCallback!("SIGNED_OUT", null);
    });
    expect(capturedClient!.getQueryData(["customers", 1, ""])).toBeUndefined();

    // USER_UPDATED -> must cancel & clear
    capturedClient!.setQueryData(["reports", "list"], [{ id: "r-1" }]);
    act(() => {
      authStateCallback!("USER_UPDATED", { user: { id: "user-viewer-b" } });
    });
    expect(capturedClient!.getQueryData(["reports", "list"])).toBeUndefined();
  });

  it("cancels in-flight queries on sign-out so stale responses never populate the next session", async () => {
    let capturedClient: QueryClient | null = null;
    function Probe() {
      capturedClient = useQueryClient();
      return <span>probe</span>;
    }

    render(
      <Providers>
        <Probe />
      </Providers>
    );

    let resolveFetch!: (val: string) => void;
    const inflightPromise = capturedClient!.fetchQuery({
      queryKey: ["transactions", 1, "", "", "", "90", "occurred_at", "desc"],
      queryFn: ({ signal }) =>
        new Promise<string>((resolve, reject) => {
          resolveFetch = resolve;
          signal.addEventListener("abort", () => reject(new Error("aborted")));
        }),
    });

    act(() => {
      authStateCallback!("SIGNED_OUT", null);
    });

    resolveFetch("stale-admin-payload");
    await expect(inflightPromise).rejects.toThrow();
    expect(
      capturedClient!.getQueryData(["transactions", 1, "", "", "", "90", "occurred_at", "desc"])
    ).toBeUndefined();
  });
});
