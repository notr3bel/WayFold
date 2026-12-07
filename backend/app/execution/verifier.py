from dataclasses import dataclass
from uuid import UUID

from app.execution.context import ActionExecutionContext, parse_iso_datetime
from app.models.commerce import Customer
from app.models.operations import Report
from app.schemas.artifacts import (
    AffectedCustomersResult,
    FailureAnalysisResult,
    ProductComparisonResult,
    ProductRankingResult,
    ReportResult,
    RevenueSummaryResult,
    TransactionQueryResult,
    WorkspaceCompositionResult,
)
from pydantic import BaseModel
from sqlalchemy import func, select


@dataclass(frozen=True, slots=True)
class VerificationOutcome:
    passed: bool
    notes: list[str]
    failure_reason: str | None = None


def _verify_scoped_product_ids(
    raw_expected: object,
    returned_ids: list[UUID],
    missing_ids: list[UUID],
    label: str,
    notes: list[str],
) -> VerificationOutcome | None:
    """Ensure scoped product results preserve the exact inherited product_id set."""
    if not isinstance(raw_expected, list) or not raw_expected:
        return None
    try:
        expected_set = {UUID(str(pid)) for pid in raw_expected}
    except (ValueError, TypeError):
        return VerificationOutcome(
            False, notes, "Invalid expected product_ids parameter during verification."
        )
    returned_set = set(returned_ids)
    if len(returned_ids) != len(returned_set):
        return VerificationOutcome(
            False, notes, f"Duplicate product IDs detected in scoped {label} result."
        )
    if not returned_set.issubset(expected_set):
        return VerificationOutcome(
            False,
            notes,
            f"Scoped {label} result contains substituted or unexpected product ID(s).",
        )
    unaccounted = expected_set - returned_set - set(missing_ids)
    if unaccounted:
        return VerificationOutcome(
            False,
            notes,
            f"Scoped {label} result silently omitted expected product ID(s).",
        )
    return None


async def verify_action_output(
    action_id: str,
    artifact: BaseModel,
    actx: ActionExecutionContext,
) -> VerificationOutcome:
    """Verify schema, business invariants, and persisted state for an action's output."""
    notes: list[str] = [f"Schema validated: {type(artifact).__name__}"]
    org_id = actx.user_ctx.organization_id

    if isinstance(artifact, TransactionQueryResult):
        f = artifact.applied_filters
        req_status = f.get("status")
        req_gw = f.get("payment_gateway")
        req_limit = int(f.get("limit") or 25)
        start_dt = parse_iso_datetime(f["start_date"]) if "start_date" in f else None
        end_dt = parse_iso_datetime(f["end_date"]) if "end_date" in f else None
        if artifact.returned_count > req_limit:
            return VerificationOutcome(
                False,
                notes,
                f"Returned {artifact.returned_count} records exceeding limit {req_limit}.",
            )
        for rec in artifact.records:
            if req_status and rec.status != req_status:
                return VerificationOutcome(
                    False, notes, f"Record {rec.reference} has status {rec.status} != {req_status}."
                )
            if req_gw and rec.payment_gateway != req_gw:
                return VerificationOutcome(
                    False,
                    notes,
                    f"Record {rec.reference} has gateway {rec.payment_gateway} != {req_gw}.",
                )
            if start_dt and parse_iso_datetime(rec.occurred_at) < start_dt:
                return VerificationOutcome(False, notes, "Record occurred_at precedes start_date.")
            if end_dt and parse_iso_datetime(rec.occurred_at) > end_dt:
                return VerificationOutcome(False, notes, "Record occurred_at exceeds end_date.")
        notes.append(f"Filter invariants verified across {artifact.returned_count} record(s).")

    elif isinstance(artifact, FailureAnalysisResult):
        if artifact.failed_transaction_count > artifact.total_transactions_in_scope:
            return VerificationOutcome(
                False, notes, "Failed transaction count exceeds total transactions in scope."
            )
        if not (0 <= artifact.failure_rate_bps <= 10_000):
            return VerificationOutcome(False, notes, "Failure rate bps out of [0, 10000] range.")
        notes.append("Failure rate denominator and bounds verified.")

    elif isinstance(artifact, AffectedCustomersResult):
        if artifact.customers:
            cust_ids = [c.customer_id for c in artifact.customers]
            cnt_stmt = select(func.count(Customer.id)).where(
                Customer.organization_id == org_id,
                Customer.id.in_(cust_ids),
            )
            owned_count = int((await actx.session.execute(cnt_stmt)).scalar_one() or 0)
            if owned_count != len(cust_ids):
                return VerificationOutcome(
                    False, notes, "Affected customer ownership verification failed."
                )
        notes.append(f"Verified tenant ownership for {len(artifact.customers)} customer(s).")

    elif isinstance(artifact, ProductRankingResult):
        scoped_err = _verify_scoped_product_ids(
            actx.parameters.get("product_ids"),
            [item.product_id for item in artifact.items],
            artifact.missing_product_ids,
            "ranking",
            notes,
        )
        if scoped_err is not None:
            return scoped_err

        metric_attr = (
            "units_sold"
            if artifact.ranking_metric == "units_sold"
            else "transaction_count"
            if artifact.ranking_metric == "transaction_count"
            else "revenue_cents"
        )
        prev_val: int | None = None
        for idx, item in enumerate(artifact.items, start=1):
            if item.rank != idx:
                return VerificationOutcome(
                    False, notes, f"Non-sequential rank {item.rank} != {idx}."
                )
            val = getattr(item, metric_attr)
            if prev_val is not None and val > prev_val:
                return VerificationOutcome(
                    False, notes, f"Ranking order violated for metric {artifact.ranking_metric}."
                )
            prev_val = val
        notes.append(f"Deterministic ordering verified for metric '{artifact.ranking_metric}'.")

    elif isinstance(artifact, ProductComparisonResult):
        if artifact.compared_count != len(artifact.products):
            return VerificationOutcome(False, notes, "Compared count mismatch.")
        scoped_err = _verify_scoped_product_ids(
            actx.parameters.get("product_ids"),
            [p.product_id for p in artifact.products],
            artifact.missing_product_ids,
            "comparison",
            notes,
        )
        if scoped_err is not None:
            return scoped_err
        notes.append(f"Verified {artifact.compared_count} compared product(s).")

    elif isinstance(artifact, RevenueSummaryResult):
        if artifact.net_revenue_cents != artifact.gross_revenue_cents - artifact.refunded_cents:
            return VerificationOutcome(
                False, notes, "Net revenue arithmetic reconciliation failed."
            )
        if not (0 <= artifact.success_rate_bps <= 10_000):
            return VerificationOutcome(False, notes, "Success rate bps out of bounds.")
        notes.append("Minor-unit monetary arithmetic reconciled.")

    elif isinstance(artifact, ReportResult):
        stmt = select(Report).where(
            Report.id == artifact.report_id,
            Report.organization_id == org_id,
        )
        persisted = (await actx.session.execute(stmt)).scalar_one_or_none()
        if persisted is None:
            return VerificationOutcome(
                False, notes, f"Persisted report {artifact.report_id} not found for organization."
            )
        notes.append(f"Persisted report {artifact.report_id} verified in database.")

    elif isinstance(artifact, WorkspaceCompositionResult):
        for comp in artifact.components:
            if comp.source_artifact not in actx.upstream_artifacts:
                return VerificationOutcome(
                    False,
                    notes,
                    f"Workspace component '{comp.component_id}' references missing artifact '{comp.source_artifact}'.",
                )
        notes.append(f"Verified {len(artifact.components)} allowlisted workspace component(s).")

    return VerificationOutcome(True, notes)
