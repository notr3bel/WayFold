"use client";

import { useQuery } from "@tanstack/react-query";
import { Building2, Shield, User } from "lucide-react";

import { ErrorState } from "@/components/shared/state-views";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { workspaceApi } from "@/services/workspace";

const ROLE_CAPABILITIES: Record<string, string[]> = {
  ADMIN: [
    "Read all organization business data",
    "Generate analytical reports and export CSV ledgers",
    "Manage permitted business records",
    "Approve sensitive workflow actions (Milestone 2)",
  ],
  OPERATOR: [
    "Read all organization business data",
    "Generate analytical reports and export CSV ledgers",
    "Perform explicitly permitted operational actions",
  ],
  ANALYST: [
    "Read all organization business data",
    "Generate analytical reports and export CSV ledgers",
    "No sensitive mutation permissions",
  ],
  VIEWER: [
    "Read-only access to permitted workspace resources",
    "Report generation and CSV export are restricted",
  ],
};

export function SettingsView() {
  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: workspaceApi.getMe,
  });

  if (meQuery.isError) {
    return (
      <ErrorState
        title="Unable to load account settings"
        message={meQuery.error.message}
        onRetry={() => meQuery.refetch()}
      />
    );
  }

  const user = meQuery.data;
  const capabilities = user ? ROLE_CAPABILITIES[user.role] ?? [] : [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[#243337]">
          Settings
        </h1>
        <p className="mt-1 text-sm text-[#65736F]">
          Authenticated profile, organization membership, and role permissions.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center gap-2">
            <User className="h-4 w-4 text-[#173E43]" />
            <CardTitle>Profile</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {meQuery.isLoading ? (
              <Skeleton className="h-24 w-full" />
            ) : (
              <>
                <Row label="Full Name" value={user?.full_name ?? "Not specified"} />
                <Row label="Email" value={user?.email ?? "—"} mono />
                <Row label="User ID" value={user?.user_id ?? "—"} mono />
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center gap-2">
            <Building2 className="h-4 w-4 text-[#173E43]" />
            <CardTitle>Organization Membership</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {meQuery.isLoading ? (
              <Skeleton className="h-24 w-full" />
            ) : (
              <>
                <Row label="Organization" value={user?.organization.name ?? "—"} />
                <Row label="Slug" value={user?.organization.slug ?? "—"} mono />
                <Row label="Assigned Role" value={user?.role ?? "—"} mono />
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center gap-2">
          <Shield className="h-4 w-4 text-[#173E43]" />
          <CardTitle>Effective Role Permissions</CardTitle>
        </CardHeader>
        <CardContent>
          {meQuery.isLoading ? (
            <Skeleton className="h-20 w-full" />
          ) : (
            <ul className="list-disc space-y-1.5 pl-5 text-sm text-[#243337]">
              {capabilities.map((cap) => (
                <li key={cap}>{cap}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function Row({
  label,
  value,
  mono = false,
}: {
  label: string;
  value: string;
  mono?: boolean;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DDE2DC] pb-2 last:border-b-0 last:pb-0">
      <span className="text-xs font-medium text-[#65736F]">{label}</span>
      <span className={mono ? "font-mono text-xs text-[#243337]" : "text-sm text-[#243337]"}>
        {value}
      </span>
    </div>
  );
}
