import { EmptyState } from "@/components/shared/state-views";

export default function AuditTrailPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[#243337]">
          Audit Trail
        </h1>
        <p className="mt-1 text-sm text-[#65736F]">
          Immutable record of authenticated operator actions and workflow approvals.
        </p>
      </div>

      <EmptyState
        badge="APPLICATION AUDIT RECORDS"
        title="Audit Trail Viewer"
        description="Application audit records for workflow planning lifecycle events (workflow.plan_created, workflow.plan_denied, workflow.plan_cancelled) are recorded in PostgreSQL. A dedicated Audit Trail filter view will be expanded in Milestone 3."
      />
    </div>
  );
}
