from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from app.core.security import sanitize_csv_cell
from app.execution.context import ActionExecutionContext, parse_iso_datetime
from app.execution.errors import ActionExecutionError
from app.execution.export_contract import build_report_export_endpoint
from app.execution.workspace_composer import compose_workspace_contract
from app.models.commerce import (
    Customer,
    Product,
    Transaction,
    TransactionEvent,
    TransactionItem,
)
from app.models.operations import Report
from app.repositories.customer_repo import CustomerRepository
from app.repositories.dashboard_repo import DashboardRepository
from app.repositories.product_repo import ProductRepository
from app.repositories.report_repo import ReportRepository
from app.repositories.transaction_repo import TRANSACTION_SORT_COLUMNS, TransactionRepository
from app.schemas.artifacts import (
    AffectedCustomerItem,
    AffectedCustomersResult,
    CsvExportResult,
    CustomerActivityResult,
    CustomerDetailResult,
    CustomerQueryResult,
    CustomerRecordPreview,
    FailureAnalysisResult,
    FailureEvidenceEvent,
    FailureReasonCount,
    GatewayComparisonResult,
    GatewayComparisonRow,
    GatewayFailureBreakdown,
    ProductComparisonItem,
    ProductComparisonResult,
    ProductQueryResult,
    ProductRankingResult,
    ProductRecordPreview,
    RankedProductItem,
    ReportResult,
    RevenueSummaryResult,
    RevenueTrendPoint,
    RevenueTrendResult,
    TemporalFailureBucket,
    TransactionDetailResult,
    TransactionEventPreview,
    TransactionItemPreview,
    TransactionQueryResult,
    TransactionRecordPreview,
    WorkspaceCompositionResult,
)
from pydantic import BaseModel
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError

ActionHandler = Callable[[ActionExecutionContext], Awaitable[BaseModel]]

MAX_PREVIEW_RECORDS = 25


def _default_window(params: dict[str, Any]) -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    end_date = parse_iso_datetime(params.get("end_date"), default=now)
    start_date = parse_iso_datetime(params.get("start_date"), default=end_date - timedelta(days=30))
    return start_date, end_date


async def handle_query_transactions(actx: ActionExecutionContext) -> TransactionQueryResult:
    params = dict(actx.parameters)
    org_id = actx.user_ctx.organization_id
    start_date, end_date = _default_window(params)
    status = params.get("status")
    payment_method = params.get("payment_method")
    payment_gateway = params.get("payment_gateway")
    customer_id = params.get("customer_id")
    min_amount = params.get("min_amount_cents")
    max_amount = params.get("max_amount_cents")
    sort_by = str(params.get("sort_by") or "occurred_at")
    if sort_by not in TRANSACTION_SORT_COLUMNS:
        sort_by = "occurred_at"
    sort_order = "asc" if str(params.get("sort_order") or "desc").lower() == "asc" else "desc"
    limit = min(max(int(params.get("limit") or 20), 1), MAX_PREVIEW_RECORDS)

    filters = [
        Transaction.organization_id == org_id,
        Transaction.occurred_at >= start_date,
        Transaction.occurred_at <= end_date,
    ]
    if status:
        filters.append(Transaction.status == str(status))
    if payment_method:
        filters.append(Transaction.payment_method == str(payment_method))
    if payment_gateway:
        filters.append(Transaction.payment_gateway == str(payment_gateway))
    if customer_id:
        filters.append(Transaction.customer_id == UUID(str(customer_id)))
    if min_amount is not None:
        filters.append(Transaction.amount_cents >= int(min_amount))
    if max_amount is not None:
        filters.append(Transaction.amount_cents <= int(max_amount))

    agg_stmt = select(
        func.count(Transaction.id).label("total_matching"),
        func.coalesce(func.sum(Transaction.amount_cents), 0).label("total_amount_cents"),
    ).where(*filters)
    agg = (await actx.session.execute(agg_stmt)).one()

    sort_col = TRANSACTION_SORT_COLUMNS[sort_by]
    order_expr = sort_col.desc() if sort_order == "desc" else sort_col.asc()

    stmt = (
        select(
            Transaction.id,
            Transaction.reference,
            Transaction.customer_id,
            Customer.name.label("customer_name"),
            Transaction.status,
            Transaction.amount_cents,
            Transaction.currency,
            Transaction.payment_method,
            Transaction.payment_gateway,
            Transaction.failure_code,
            Transaction.failure_reason,
            Transaction.occurred_at,
        )
        .join(
            Customer,
            (Customer.id == Transaction.customer_id)
            & (Customer.organization_id == Transaction.organization_id),
        )
        .where(*filters)
        .order_by(order_expr, Transaction.id.desc())
        .limit(limit)
    )
    rows = (await actx.session.execute(stmt)).all()
    records = [
        TransactionRecordPreview(
            id=r.id,
            reference=r.reference,
            customer_id=r.customer_id,
            customer_name=r.customer_name,
            status=r.status,
            amount_cents=int(r.amount_cents),
            currency=r.currency,
            payment_method=r.payment_method,
            payment_gateway=r.payment_gateway,
            failure_code=r.failure_code,
            failure_reason=r.failure_reason,
            occurred_at=r.occurred_at,
        )
        for r in rows
    ]
    return TransactionQueryResult(
        total_matching=int(agg.total_matching or 0),
        returned_count=len(records),
        total_amount_cents=int(agg.total_amount_cents or 0),
        applied_filters={
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            **({"status": str(status)} if status else {}),
            **({"payment_gateway": str(payment_gateway)} if payment_gateway else {}),
            **({"payment_method": str(payment_method)} if payment_method else {}),
            "sort_by": sort_by,
            "sort_order": sort_order,
            "limit": limit,
        },
        records=records,
    )


async def handle_get_transaction_details(actx: ActionExecutionContext) -> TransactionDetailResult:
    org_id = actx.user_ctx.organization_id
    tx_id_raw = actx.parameters.get("transaction_id")
    repo = TransactionRepository(actx.session)

    tx = None
    if tx_id_raw:
        tx = await repo.get_transaction_detail(org_id, UUID(str(tx_id_raw)))
    else:
        stmt = (
            select(Transaction.id)
            .where(Transaction.organization_id == org_id)
            .order_by(Transaction.occurred_at.desc())
            .limit(1)
        )
        latest_id = (await actx.session.execute(stmt)).scalar_one_or_none()
        if latest_id is not None:
            tx = await repo.get_transaction_detail(org_id, latest_id)

    if tx is None:
        raise ActionExecutionError("TRANSACTION_NOT_FOUND", "Target transaction was not found.")

    return TransactionDetailResult(
        transaction_id=tx.id,
        reference=tx.reference,
        customer_id=tx.customer_id,
        customer_name=tx.customer.name if tx.customer else "Unknown",
        status=tx.status,
        amount_cents=int(tx.amount_cents),
        currency=tx.currency,
        payment_method=tx.payment_method,
        payment_gateway=tx.payment_gateway,
        failure_code=tx.failure_code,
        failure_reason=tx.failure_reason,
        occurred_at=tx.occurred_at,
        items=[
            TransactionItemPreview(
                product_id=item.product_id,
                product_name=item.product.name if item.product else "Product",
                sku=item.product.sku if item.product else "SKU",
                quantity=int(item.quantity),
                unit_price_cents=int(item.unit_price_cents),
                total_cents=int(item.total_cents),
            )
            for item in tx.items
        ],
        events=[
            TransactionEventPreview(
                id=ev.id,
                event_type=ev.event_type,
                gateway_status=ev.status,
                message=ev.message,
                occurred_at=ev.occurred_at,
            )
            for ev in tx.events
        ],
    )


async def handle_analyze_failures(actx: ActionExecutionContext) -> FailureAnalysisResult:
    return await _analyze_failures_impl(actx, include_events=True)


async def handle_analyze_failures_fallback(actx: ActionExecutionContext) -> FailureAnalysisResult:
    """Registered fallback path aggregating transaction statuses/reasons without event logs."""
    return await _analyze_failures_impl(actx, include_events=False)


async def _analyze_failures_impl(
    actx: ActionExecutionContext, *, include_events: bool
) -> FailureAnalysisResult:
    params = dict(actx.parameters)
    tx_artifact = actx.upstream_artifacts.get("transaction_set")
    if isinstance(tx_artifact, TransactionQueryResult) and tx_artifact.applied_filters:
        f = tx_artifact.applied_filters
        start_date = parse_iso_datetime(f.get("start_date"))
        end_date = parse_iso_datetime(f.get("end_date"))
        gateway_filter = f.get("payment_gateway") or params.get("payment_gateway")
    else:
        start_date, end_date = _default_window(params)
        gateway_filter = params.get("payment_gateway")

    org_id = actx.user_ctx.organization_id
    base_filters = [
        Transaction.organization_id == org_id,
        Transaction.occurred_at >= start_date,
        Transaction.occurred_at <= end_date,
    ]
    if gateway_filter:
        base_filters.append(Transaction.payment_gateway == str(gateway_filter))

    # 1. Overall denominator + failed totals
    overall_stmt = select(
        func.count(Transaction.id).label("total_tx"),
        func.coalesce(func.sum(case((Transaction.status == "failed", 1), else_=0)), 0).label(
            "failed_tx"
        ),
        func.coalesce(
            func.sum(case((Transaction.status == "failed", Transaction.amount_cents), else_=0)),
            0,
        ).label("failed_amount_cents"),
    ).where(*base_filters)
    overall = (await actx.session.execute(overall_stmt)).one()

    affected_cust_stmt = select(func.count(func.distinct(Transaction.customer_id))).where(
        *base_filters, Transaction.status == "failed"
    )
    affected_customers = int((await actx.session.execute(affected_cust_stmt)).scalar_one() or 0)

    total_tx = int(overall.total_tx or 0)
    failed_tx = int(overall.failed_tx or 0)
    failed_amount = int(overall.failed_amount_cents or 0)
    failure_rate_bps = (failed_tx * 10_000) // total_tx if total_tx > 0 else 0

    # 2. Failure reasons
    reason_stmt = (
        select(
            func.coalesce(Transaction.failure_code, "UNKNOWN").label("failure_code"),
            func.coalesce(Transaction.failure_reason, "Unspecified failure").label(
                "failure_reason"
            ),
            func.count(Transaction.id).label("cnt"),
            func.coalesce(func.sum(Transaction.amount_cents), 0).label("amount_cents"),
        )
        .where(*base_filters, Transaction.status == "failed")
        .group_by(Transaction.failure_code, Transaction.failure_reason)
        .order_by(func.count(Transaction.id).desc())
        .limit(10)
    )
    reason_rows = (await actx.session.execute(reason_stmt)).all()
    reasons = [
        FailureReasonCount(
            failure_code=str(r.failure_code),
            failure_reason=str(r.failure_reason),
            count=int(r.cnt),
            amount_cents=int(r.amount_cents or 0),
        )
        for r in reason_rows
    ]

    # 3. Gateway-level failure distribution
    gw_stmt = (
        select(
            Transaction.payment_gateway,
            func.count(Transaction.id).label("total_tx"),
            func.coalesce(func.sum(case((Transaction.status == "failed", 1), else_=0)), 0).label(
                "failed_tx"
            ),
            func.coalesce(
                func.sum(case((Transaction.status == "failed", Transaction.amount_cents), else_=0)),
                0,
            ).label("failed_amount_cents"),
        )
        .where(*base_filters)
        .group_by(Transaction.payment_gateway)
        .order_by(
            func.coalesce(func.sum(case((Transaction.status == "failed", 1), else_=0)), 0).desc(),
            Transaction.payment_gateway.asc(),
        )
    )
    gw_rows = (await actx.session.execute(gw_stmt)).all()
    gw_breakdown = [
        GatewayFailureBreakdown(
            payment_gateway=r.payment_gateway,
            total_transactions=int(r.total_tx or 0),
            failed_transactions=int(r.failed_tx or 0),
            failure_rate_bps=(
                (int(r.failed_tx or 0) * 10_000) // int(r.total_tx)
                if int(r.total_tx or 0) > 0
                else 0
            ),
            failed_amount_cents=int(r.failed_amount_cents or 0),
        )
        for r in gw_rows
    ]

    # 4. Temporal failure pattern (daily buckets)
    day_expr = func.date(Transaction.occurred_at)
    temporal_stmt = (
        select(
            day_expr.label("bucket_date"),
            func.count(Transaction.id).label("failed_count"),
            func.coalesce(func.sum(Transaction.amount_cents), 0).label("failed_amount_cents"),
        )
        .where(*base_filters, Transaction.status == "failed")
        .group_by(day_expr)
        .order_by(day_expr.asc())
        .limit(31)
    )
    temporal_rows = (await actx.session.execute(temporal_stmt)).all()
    temporal = [
        TemporalFailureBucket(
            bucket_date=str(r.bucket_date),
            failed_count=int(r.failed_count),
            failed_amount_cents=int(r.failed_amount_cents or 0),
        )
        for r in temporal_rows
    ]

    # 5. Supporting TransactionEvent evidence
    events: list[FailureEvidenceEvent] = []
    if include_events:
        ev_stmt = (
            select(
                Transaction.reference,
                Transaction.payment_gateway,
                TransactionEvent.event_type,
                TransactionEvent.status.label("gateway_status"),
                TransactionEvent.message,
                TransactionEvent.occurred_at,
            )
            .join(
                Transaction,
                (Transaction.id == TransactionEvent.transaction_id)
                & (Transaction.organization_id == TransactionEvent.organization_id),
            )
            .where(*base_filters, Transaction.status == "failed")
            .order_by(TransactionEvent.occurred_at.desc())
            .limit(12)
        )
        ev_rows = (await actx.session.execute(ev_stmt)).all()
        events = [
            FailureEvidenceEvent(
                transaction_reference=r.reference,
                payment_gateway=r.payment_gateway,
                event_type=r.event_type,
                gateway_status=r.gateway_status,
                message=r.message,
                occurred_at=r.occurred_at,
            )
            for r in ev_rows
        ]

    # Deterministic evidence-based explanation (facts vs inferred findings)
    observed_facts: list[str] = [
        f"{failed_tx} of {total_tx} transactions failed ({failure_rate_bps / 100:.2f}% failure rate) "
        f"affecting {affected_customers} customers."
    ]
    if reasons:
        top_r = reasons[0]
        observed_facts.append(
            f"Top failure code is {top_r.failure_code} ({top_r.count} occurrences): {top_r.failure_reason}."
        )
    if gw_breakdown:
        top_gw = gw_breakdown[0]
        observed_facts.append(
            f"Gateway {top_gw.payment_gateway} recorded {top_gw.failed_transactions} failures "
            f"out of {top_gw.total_transactions} transactions "
            f"({top_gw.failure_rate_bps / 100:.2f}% gateway failure rate)."
        )

    inferred_findings: list[str] = []
    confidence: str = "low"
    if failed_tx > 0 and gw_breakdown:
        top_gw = gw_breakdown[0]
        share = top_gw.failed_transactions / failed_tx
        timeout_events = sum(
            1
            for e in events
            if e.payment_gateway == top_gw.payment_gateway
            and ("timeout" in e.event_type.lower() or "timeout" in e.message.lower())
        )
        if share >= 0.6 and top_gw.failure_rate_bps >= 1500:
            confidence = "high" if timeout_events > 0 else "medium"
            inferred_findings.append(
                f"Likely gateway-level incident isolated to {top_gw.payment_gateway} "
                f"({share * 100:.1f}% of all failures in window"
                + (f", corroborated by {timeout_events} timeout event(s)" if timeout_events else "")
                + ")."
            )
        elif reasons:
            confidence = "medium"
            inferred_findings.append(
                f"Failures are distributed across gateways; primary driver appears to be "
                f"{reasons[0].failure_code}."
            )
    elif failed_tx == 0:
        confidence = "high"
        inferred_findings.append(
            "No failed transactions were observed in the selected time window."
        )

    missing_evidence: list[str] = []
    analysis_limitations: list[str] = []
    fallback_reason: str | None = None
    if not include_events:
        confidence = "low"
        fallback_reason = "Transaction gateway lifecycle events were unavailable; used transaction-level fallback aggregation."
        missing_evidence.append(
            "Gateway lifecycle events (transaction_events) were excluded in fallback mode."
        )
        analysis_limitations.append(
            "Reduced evidence coverage: transaction failure codes indicate correlation, not definitive gateway root cause."
        )
        inferred_findings = [
            "Fallback aggregation completed from transaction records only; gateway event corroboration is unavailable."
        ]

    return FailureAnalysisResult(
        total_transactions_in_scope=total_tx,
        failed_transaction_count=failed_tx,
        failure_rate_bps=failure_rate_bps,
        affected_customer_count=affected_customers,
        affected_amount_cents=failed_amount,
        top_failure_reasons=reasons,
        gateway_distribution=gw_breakdown,
        temporal_pattern=temporal,
        supporting_events=events,
        observed_facts=observed_facts,
        inferred_findings=inferred_findings,
        confidence_level=confidence,  # type: ignore[arg-type]
        missing_evidence=missing_evidence,
        analysis_limitations=analysis_limitations,
        fallback_used=not include_events,
        fallback_reason=fallback_reason,
    )


async def handle_compare_gateways(actx: ActionExecutionContext) -> GatewayComparisonResult:
    start_date, end_date = _default_window(dict(actx.parameters))
    org_id = actx.user_ctx.organization_id

    stmt = (
        select(
            Transaction.payment_gateway,
            func.count(Transaction.id).label("total_tx"),
            func.coalesce(func.sum(case((Transaction.status == "succeeded", 1), else_=0)), 0).label(
                "succeeded_tx"
            ),
            func.coalesce(func.sum(case((Transaction.status == "failed", 1), else_=0)), 0).label(
                "failed_tx"
            ),
            func.coalesce(
                func.sum(
                    case((Transaction.status == "succeeded", Transaction.amount_cents), else_=0)
                ),
                0,
            ).label("succeeded_volume_cents"),
            func.coalesce(
                func.sum(case((Transaction.status == "failed", Transaction.amount_cents), else_=0)),
                0,
            ).label("failed_volume_cents"),
        )
        .where(
            Transaction.organization_id == org_id,
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at <= end_date,
        )
        .group_by(Transaction.payment_gateway)
        .order_by(func.count(Transaction.id).desc(), Transaction.payment_gateway.asc())
    )
    rows = (await actx.session.execute(stmt)).all()
    gateways = []
    for r in rows:
        total = int(r.total_tx or 0)
        succ = int(r.succeeded_tx or 0)
        fail = int(r.failed_tx or 0)
        gateways.append(
            GatewayComparisonRow(
                payment_gateway=r.payment_gateway,
                total_transactions=total,
                succeeded_transactions=succ,
                failed_transactions=fail,
                success_rate_bps=(succ * 10_000) // total if total > 0 else 0,
                failure_rate_bps=(fail * 10_000) // total if total > 0 else 0,
                succeeded_volume_cents=int(r.succeeded_volume_cents or 0),
                failed_volume_cents=int(r.failed_volume_cents or 0),
            )
        )
    return GatewayComparisonResult(gateways=gateways)


async def handle_get_affected_customers(actx: ActionExecutionContext) -> AffectedCustomersResult:
    params = dict(actx.parameters)
    tx_artifact = actx.upstream_artifacts.get("transaction_set")
    if isinstance(tx_artifact, TransactionQueryResult) and tx_artifact.applied_filters:
        f = tx_artifact.applied_filters
        start_date = parse_iso_datetime(f.get("start_date"))
        end_date = parse_iso_datetime(f.get("end_date"))
        gateway_filter = f.get("payment_gateway") or params.get("payment_gateway")
    else:
        start_date, end_date = _default_window(params)
        gateway_filter = params.get("payment_gateway")

    org_id = actx.user_ctx.organization_id
    filters = [
        Transaction.organization_id == org_id,
        Transaction.status == "failed",
        Transaction.occurred_at >= start_date,
        Transaction.occurred_at <= end_date,
    ]
    if gateway_filter:
        filters.append(Transaction.payment_gateway == str(gateway_filter))

    agg_stmt = select(
        func.count(func.distinct(Transaction.customer_id)).label("total_customers"),
        func.coalesce(func.sum(Transaction.amount_cents), 0).label("total_amount_cents"),
    ).where(*filters)
    agg = (await actx.session.execute(agg_stmt)).one()

    stmt = (
        select(
            Customer.id,
            Customer.name,
            Customer.company,
            Customer.segment,
            func.count(Transaction.id).label("failed_count"),
            func.coalesce(func.sum(Transaction.amount_cents), 0).label("affected_amount_cents"),
            func.max(Transaction.occurred_at).label("last_failed_at"),
        )
        .join(
            Transaction,
            (Transaction.customer_id == Customer.id)
            & (Transaction.organization_id == Customer.organization_id),
        )
        .where(*filters)
        .group_by(Customer.id, Customer.name, Customer.company, Customer.segment)
        .order_by(
            func.coalesce(func.sum(Transaction.amount_cents), 0).desc(),
            Customer.name.asc(),
        )
        .limit(MAX_PREVIEW_RECORDS)
    )
    rows = (await actx.session.execute(stmt)).all()
    customers = [
        AffectedCustomerItem(
            customer_id=r.id,
            customer_name=r.name,
            company=r.company,
            segment=r.segment,
            failed_transaction_count=int(r.failed_count),
            affected_amount_cents=int(r.affected_amount_cents or 0),
            last_failed_at=r.last_failed_at,
        )
        for r in rows
    ]
    return AffectedCustomersResult(
        total_affected_customers=int(agg.total_customers or 0),
        total_affected_amount_cents=int(agg.total_amount_cents or 0),
        customers=customers,
    )


async def handle_query_customers(actx: ActionExecutionContext) -> CustomerQueryResult:
    params = dict(actx.parameters)
    repo = CustomerRepository(actx.session)
    limit = min(max(int(params.get("limit") or 20), 1), MAX_PREVIEW_RECORDS)
    items, total = await repo.list_customers(
        actx.user_ctx.organization_id,
        page=1,
        page_size=limit,
        search=params.get("search"),
        status=params.get("status"),
    )
    return CustomerQueryResult(
        total_matching=total,
        returned_count=len(items),
        customers=[
            CustomerRecordPreview(
                customer_id=row["id"],  # type: ignore[arg-type]
                name=str(row["name"]),
                company=str(row["company"]) if row["company"] else None,
                segment=str(row["segment"]),
                country=str(row["country"]),
                status=str(row["status"]),
                transaction_count=int(row["transaction_count"]),  # type: ignore[arg-type]
                total_spent_cents=int(row["total_spent_cents"]),  # type: ignore[arg-type]
            )
            for row in items
        ],
    )


async def handle_get_customer_details(actx: ActionExecutionContext) -> CustomerDetailResult:
    org_id = actx.user_ctx.organization_id
    repo = CustomerRepository(actx.session)
    cust_id_raw = actx.parameters.get("customer_id")
    if cust_id_raw:
        cust_id = UUID(str(cust_id_raw))
    else:
        customer_query = str(actx.parameters.get("customer_query") or "").strip()
        if not customer_query:
            raise ActionExecutionError(
                "CUSTOMER_REQUIRED",
                "A specific customer reference is required to inspect customer details.",
            )
        pattern = f"%{customer_query}%"
        rows = list(
            (
                await actx.session.execute(
                    select(Customer.id)
                    .where(
                        Customer.organization_id == org_id,
                        or_(Customer.name.ilike(pattern), Customer.email.ilike(pattern)),
                    )
                    .order_by(Customer.name.asc())
                    .limit(2)
                )
            )
            .scalars()
            .all()
        )
        if not rows:
            raise ActionExecutionError(
                "CUSTOMER_NOT_FOUND",
                f"No customer found matching '{customer_query}'.",
            )
        if len(rows) > 1:
            raise ActionExecutionError(
                "AMBIGUOUS_CUSTOMER",
                f"Multiple customers match '{customer_query}'; select a specific customer.",
            )
        cust_id = rows[0]

    detail = await repo.get_customer_detail(org_id, cust_id)
    if detail is None:
        raise ActionExecutionError("CUSTOMER_NOT_FOUND", "Customer not found.")
    c = detail["customer"]
    stats = detail["stats"]
    return CustomerDetailResult(
        customer_id=c.id,  # type: ignore[attr-defined]
        name=c.name,  # type: ignore[attr-defined]
        company=c.company,  # type: ignore[attr-defined]
        segment=c.segment,  # type: ignore[attr-defined]
        country=c.country,  # type: ignore[attr-defined]
        status=c.status,  # type: ignore[attr-defined]
        total_transactions=int(stats["total_transactions"]),  # type: ignore[index]
        succeeded_transactions=int(stats["succeeded_transactions"]),  # type: ignore[index]
        failed_transactions=int(stats["failed_transactions"]),  # type: ignore[index]
        total_spent_cents=int(stats["total_spent_cents"]),  # type: ignore[index]
    )


async def handle_analyze_customer_activity(actx: ActionExecutionContext) -> CustomerActivityResult:
    detail = actx.upstream_artifacts.get("customer_detail")
    if not isinstance(detail, CustomerDetailResult):
        detail = await handle_get_customer_details(actx)

    total = detail.total_transactions
    succ = detail.succeeded_transactions
    fail = detail.failed_transactions
    return CustomerActivityResult(
        customer_id=detail.customer_id,
        customer_name=detail.name,
        total_transactions=total,
        succeeded_transactions=succ,
        failed_transactions=fail,
        failure_rate_bps=(fail * 10_000) // total if total > 0 else 0,
        total_spent_cents=detail.total_spent_cents,
        average_order_cents=detail.total_spent_cents // succ if succ > 0 else 0,
    )


async def handle_query_products(actx: ActionExecutionContext) -> ProductQueryResult:
    params = dict(actx.parameters)
    repo = ProductRepository(actx.session)
    limit = min(max(int(params.get("limit") or 20), 1), MAX_PREVIEW_RECORDS)
    items, total = await repo.list_products(
        actx.user_ctx.organization_id,
        page=1,
        page_size=limit,
        search=params.get("search"),
        category=params.get("category"),
    )
    return ProductQueryResult(
        total_matching=total,
        returned_count=len(items),
        products=[
            ProductRecordPreview(
                product_id=row["id"],  # type: ignore[arg-type]
                sku=str(row["sku"]),
                name=str(row["name"]),
                category=str(row["category"]),
                unit_price_cents=int(row["unit_price_cents"]),  # type: ignore[arg-type]
                currency=str(row["currency"]),
                is_active=bool(row["is_active"]),
                units_sold=int(row["units_sold"]),  # type: ignore[arg-type]
                revenue_cents=int(row["revenue_cents"]),  # type: ignore[arg-type]
            )
            for row in items
        ],
    )


async def handle_rank_products(actx: ActionExecutionContext) -> ProductRankingResult:
    params = dict(actx.parameters)
    org_id = actx.user_ctx.organization_id
    start_date, end_date = _default_window(params)
    metric = str(params.get("ranking_metric") or params.get("metric") or "revenue")
    limit = min(max(int(params.get("limit") or 5), 1), MAX_PREVIEW_RECORDS)

    raw_product_ids = params.get("product_ids")
    validated_product_ids: list[UUID] = []
    if raw_product_ids is not None:
        if (
            not isinstance(raw_product_ids, list)
            or len(raw_product_ids) == 0
            or len(raw_product_ids) > 10
        ):
            raise ActionExecutionError(
                "INVALID_PARAMETERS",
                "product_ids must be a non-empty list of at most 10 product UUIDs.",
            )
        seen_pids: set[UUID] = set()
        for raw_pid in raw_product_ids:
            try:
                pid = UUID(str(raw_pid))
            except (ValueError, TypeError) as exc:
                raise ActionExecutionError(
                    "INVALID_PARAMETERS",
                    "Invalid product UUID in product_ids.",
                ) from exc
            if pid not in seen_pids:
                seen_pids.add(pid)
                validated_product_ids.append(pid)

    total_rev_stmt = (
        select(func.coalesce(func.sum(TransactionItem.total_cents), 0))
        .join(
            Transaction,
            (Transaction.id == TransactionItem.transaction_id)
            & (Transaction.organization_id == TransactionItem.organization_id),
        )
        .where(
            TransactionItem.organization_id == org_id,
            Transaction.status == "succeeded",
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at <= end_date,
        )
    )
    total_period_rev = int((await actx.session.execute(total_rev_stmt)).scalar_one() or 0)

    rev_expr = func.coalesce(func.sum(TransactionItem.total_cents), 0)
    units_expr = func.coalesce(func.sum(TransactionItem.quantity), 0)
    tx_count_expr = func.count(func.distinct(TransactionItem.transaction_id))

    if metric == "units_sold":
        primary_order = units_expr.desc()
    elif metric == "transaction_count":
        primary_order = tx_count_expr.desc()
    else:
        metric = "revenue"
        primary_order = rev_expr.desc()

    if validated_product_ids:
        matched_rev = func.coalesce(
            func.sum(case((Transaction.id.is_not(None), TransactionItem.total_cents), else_=0)),
            0,
        )
        matched_units = func.coalesce(
            func.sum(case((Transaction.id.is_not(None), TransactionItem.quantity), else_=0)),
            0,
        )
        matched_tx_count = func.count(func.distinct(Transaction.id))

        if metric == "units_sold":
            scoped_order = matched_units.desc()
        elif metric == "transaction_count":
            scoped_order = matched_tx_count.desc()
        else:
            metric = "revenue"
            scoped_order = matched_rev.desc()

        tx_join_cond = (
            (Transaction.id == TransactionItem.transaction_id)
            & (Transaction.organization_id == TransactionItem.organization_id)
            & (Transaction.status == "succeeded")
            & (Transaction.occurred_at >= start_date)
            & (Transaction.occurred_at <= end_date)
        )
        stmt = (
            select(
                Product.id,
                Product.sku,
                Product.name,
                Product.category,
                Product.unit_price_cents,
                matched_rev.label("revenue_cents"),
                matched_units.label("units_sold"),
                matched_tx_count.label("transaction_count"),
            )
            .outerjoin(
                TransactionItem,
                (TransactionItem.product_id == Product.id)
                & (TransactionItem.organization_id == Product.organization_id),
            )
            .outerjoin(Transaction, tx_join_cond)
            .where(
                Product.organization_id == org_id,
                Product.id.in_(validated_product_ids),
            )
            .group_by(
                Product.id,
                Product.sku,
                Product.name,
                Product.category,
                Product.unit_price_cents,
            )
            .order_by(scoped_order, matched_rev.desc(), Product.name.asc(), Product.id.asc())
        )
        rows = (await actx.session.execute(stmt)).all()
        if not rows:
            raise ActionExecutionError(
                "ENTITY_NOT_FOUND",
                "Inherited products could not be resolved for this organization.",
            )
    else:
        stmt = (
            select(
                Product.id,
                Product.sku,
                Product.name,
                Product.category,
                Product.unit_price_cents,
                rev_expr.label("revenue_cents"),
                units_expr.label("units_sold"),
                tx_count_expr.label("transaction_count"),
            )
            .join(
                TransactionItem,
                (TransactionItem.product_id == Product.id)
                & (TransactionItem.organization_id == Product.organization_id),
            )
            .join(
                Transaction,
                (Transaction.id == TransactionItem.transaction_id)
                & (Transaction.organization_id == TransactionItem.organization_id),
            )
            .where(
                Product.organization_id == org_id,
                Transaction.status == "succeeded",
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .group_by(
                Product.id,
                Product.sku,
                Product.name,
                Product.category,
                Product.unit_price_cents,
            )
            .order_by(primary_order, rev_expr.desc(), Product.name.asc(), Product.id.asc())
            .limit(limit)
        )
        rows = (await actx.session.execute(stmt)).all()
    ranked_items: list[RankedProductItem] = []
    for idx, r in enumerate(rows, start=1):
        rev = int(r.revenue_cents or 0)
        units = int(r.units_sold or 0)
        tx_cnt = int(r.transaction_count or 0)
        asp = rev // units if units > 0 else int(r.unit_price_cents)
        share_bps = (rev * 10_000) // total_period_rev if total_period_rev > 0 else 0
        ranked_items.append(
            RankedProductItem(
                rank=idx,
                product_id=r.id,
                sku=r.sku,
                name=r.name,
                category=r.category,
                unit_price_cents=int(r.unit_price_cents),
                revenue_cents=rev,
                units_sold=units,
                transaction_count=tx_cnt,
                average_selling_price_cents=asp,
                revenue_share_bps=share_bps,
            )
        )
    missing_ids: list[UUID] = []
    partial_warning: str | None = None
    if validated_product_ids:
        found_ids = {r.id for r in rows}
        missing_ids = [pid for pid in validated_product_ids if pid not in found_ids]
        if missing_ids:
            partial_warning = (
                f"Resolved {len(rows)} of {len(validated_product_ids)} inherited products; "
                f"{len(missing_ids)} unavailable or inaccessible."
            )

    return ProductRankingResult(
        ranking_metric=metric,
        total_period_revenue_cents=total_period_rev,
        items=ranked_items,
        missing_product_ids=missing_ids,
        partial_set_warning=partial_warning,
    )


async def handle_compare_products(actx: ActionExecutionContext) -> ProductComparisonResult:
    ranked = actx.upstream_artifacts.get("ranked_products")
    if not isinstance(ranked, ProductRankingResult):
        ranked = await handle_rank_products(actx)

    products = [
        ProductComparisonItem(
            rank=item.rank,
            product_id=item.product_id,
            sku=item.sku,
            name=item.name,
            category=item.category,
            revenue_cents=item.revenue_cents,
            units_sold=item.units_sold,
            transaction_count=item.transaction_count,
            average_selling_price_cents=item.average_selling_price_cents,
            revenue_contribution_bps=item.revenue_share_bps,
        )
        for item in ranked.items
    ]
    return ProductComparisonResult(
        ranking_metric=ranked.ranking_metric,
        compared_count=len(products),
        total_period_revenue_cents=ranked.total_period_revenue_cents,
        products=products,
        missing_product_ids=ranked.missing_product_ids,
        partial_set_warning=ranked.partial_set_warning,
    )


async def handle_calculate_revenue(actx: ActionExecutionContext) -> RevenueSummaryResult:
    start_date, end_date = _default_window(dict(actx.parameters))
    repo = ReportRepository(actx.session)
    summary = await repo.get_summary(actx.user_ctx.organization_id, start_date, end_date)
    total_tx = int(summary["total_transactions"])  # type: ignore[arg-type]
    rate_bps = int(summary["success_rate_bps"])  # type: ignore[arg-type]
    succeeded_tx = (rate_bps * total_tx + 5_000) // 10_000 if total_tx > 0 else 0
    return RevenueSummaryResult(
        period_start=start_date,
        period_end=end_date,
        gross_revenue_cents=int(summary["total_revenue_cents"]),  # type: ignore[arg-type]
        refunded_cents=int(summary["refunded_cents"]),  # type: ignore[arg-type]
        net_revenue_cents=int(summary["net_revenue_cents"]),  # type: ignore[arg-type]
        total_transactions=total_tx,
        succeeded_transactions=succeeded_tx,
        success_rate_bps=rate_bps,
    )


async def handle_get_revenue_trend(actx: ActionExecutionContext) -> RevenueTrendResult:
    start_date, end_date = _default_window(dict(actx.parameters))
    repo = DashboardRepository(actx.session)
    rows = await repo.get_revenue_trends(actx.user_ctx.organization_id, start_date, end_date)
    points = [
        RevenueTrendPoint(
            bucket_date=str(r["bucket_date"]),
            revenue_cents=int(r["revenue_cents"]),  # type: ignore[arg-type]
            transaction_count=int(r["transaction_count"]),  # type: ignore[arg-type]
            failed_count=int(r["failed_count"]),  # type: ignore[arg-type]
        )
        for r in rows
    ]
    return RevenueTrendResult(
        period_start=start_date,
        period_end=end_date,
        total_revenue_cents=sum(p.revenue_cents for p in points),
        points=points,
    )


async def handle_generate_report(actx: ActionExecutionContext) -> ReportResult:
    params = dict(actx.parameters)
    org_id = actx.user_ctx.organization_id
    start_date, end_date = _default_window(params)
    report_type = str(params.get("report_type") or "revenue_summary")
    if report_type not in ("revenue_summary", "transaction_ledger", "gateway_health"):
        report_type = "revenue_summary"

    def _reconcile_existing(existing: Report) -> ReportResult:
        ex_start = (
            existing.period_start
            if existing.period_start.tzinfo
            else existing.period_start.replace(tzinfo=UTC)
        )
        ex_end = (
            existing.period_end
            if existing.period_end.tzinfo
            else existing.period_end.replace(tzinfo=UTC)
        )
        req_start = start_date if start_date.tzinfo else start_date.replace(tzinfo=UTC)
        req_end = end_date if end_date.tzinfo else end_date.replace(tzinfo=UTC)
        if existing.report_type != report_type or ex_start != req_start or ex_end != req_end:
            raise ActionExecutionError(
                "CONFLICTING_IDEMPOTENCY_KEY",
                "Existing committed report has conflicting parameters for this idempotency key.",
            )
        summary = existing.summary_json or {}
        return ReportResult(
            report_id=existing.id,
            title=existing.title,
            report_type=existing.report_type,
            period_start=existing.period_start,
            period_end=existing.period_end,
            net_revenue_cents=int(summary.get("net_revenue_cents", 0)),
            total_transactions=int(summary.get("total_transactions", 0)),
            created_new=False,
            export_endpoint=build_report_export_endpoint(
                existing.period_start, existing.period_end
            ),
        )

    idempotency_key = f"wf:{actx.workflow_id}:{actx.step_key}"
    existing_stmt = select(Report).where(
        Report.organization_id == org_id,
        Report.idempotency_key == idempotency_key,
    )
    existing = (await actx.session.execute(existing_stmt)).scalar_one_or_none()
    if existing is not None:
        return _reconcile_existing(existing)

    repo = ReportRepository(actx.session)
    summary_data = await repo.get_summary(org_id, start_date, end_date)
    rev_artifact = actx.upstream_artifacts.get("revenue_summary")
    net_rev = (
        rev_artifact.net_revenue_cents
        if isinstance(rev_artifact, RevenueSummaryResult)
        else int(summary_data["net_revenue_cents"])  # type: ignore[arg-type]
    )
    total_tx = (
        rev_artifact.total_transactions
        if isinstance(rev_artifact, RevenueSummaryResult)
        else int(summary_data["total_transactions"])  # type: ignore[arg-type]
    )
    window_label = f"{start_date.date().isoformat()} to {end_date.date().isoformat()}"
    title_prefixes = {
        "revenue_summary": "Revenue Summary",
        "gateway_health": "Gateway Health",
        "transaction_ledger": "Transaction Ledger",
    }
    title = f"{title_prefixes.get(report_type, 'Revenue Summary')} ({window_label})"
    serializable_summary: dict[str, object] = {
        "report_type": report_type,
        "period_start": start_date.isoformat(),
        "period_end": end_date.isoformat(),
        "total_revenue_cents": int(summary_data["total_revenue_cents"]),  # type: ignore[arg-type]
        "refunded_cents": int(summary_data["refunded_cents"]),  # type: ignore[arg-type]
        "net_revenue_cents": net_rev,
        "total_transactions": total_tx,
        "success_rate_bps": int(summary_data["success_rate_bps"]),  # type: ignore[arg-type]
        "by_gateway": summary_data["by_gateway"],
        "by_payment_method": summary_data["by_payment_method"],
    }
    if report_type == "gateway_health":
        raw_gateways = summary_data["by_gateway"]
        gateway_health_rows = []
        if isinstance(raw_gateways, list):
            for gw in raw_gateways:
                gw_total = int(gw.get("total_transactions", 0))
                gw_ok = int(gw.get("succeeded_transactions", 0))
                gateway_health_rows.append(
                    {
                        **gw,
                        "success_rate_bps": (gw_ok * 10_000) // gw_total if gw_total > 0 else 0,
                    }
                )
        serializable_summary["report_focus"] = "gateway_health"
        serializable_summary["gateway_health"] = gateway_health_rows
    elif report_type == "transaction_ledger":
        ledger_rows = await repo.get_export_rows(org_id, start_date, end_date, limit=25)
        serializable_summary["report_focus"] = "transaction_ledger"
        serializable_summary["ledger_entries"] = ledger_rows
        serializable_summary["ledger_entry_count"] = len(ledger_rows)
    report = Report(
        organization_id=org_id,
        created_by=actx.user_ctx.user_id,
        workflow_run_id=actx.workflow_id,
        idempotency_key=idempotency_key,
        title=title,
        report_type=report_type,
        period_start=start_date,
        period_end=end_date,
        summary_json=serializable_summary,
    )
    try:
        async with actx.session.begin_nested():
            actx.session.add(report)
            await actx.session.flush()
    except IntegrityError as exc:
        concurrent = (await actx.session.execute(existing_stmt)).scalar_one_or_none()
        if concurrent is not None:
            return _reconcile_existing(concurrent)
        raise ActionExecutionError(
            "CONFLICTING_IDEMPOTENCY_KEY",
            "Report idempotency constraint rejected duplicate creation.",
        ) from exc

    return ReportResult(
        report_id=report.id,
        title=report.title,
        report_type=report.report_type,
        period_start=report.period_start,
        period_end=report.period_end,
        net_revenue_cents=net_rev,
        total_transactions=total_tx,
        created_new=True,
        export_endpoint=build_report_export_endpoint(start_date, end_date),
    )


async def handle_export_report(actx: ActionExecutionContext) -> CsvExportResult:
    params = dict(actx.parameters)
    start_date, end_date = _default_window(params)
    repo = ReportRepository(actx.session)
    rows = await repo.get_export_rows(
        actx.user_ctx.organization_id,
        start_date=start_date,
        end_date=end_date,
        limit=200,
    )
    sanitized_count = 0
    preview_lines = ["reference,occurred_at,status,amount_cents,currency,payment_gateway"]
    for row in rows[:5]:
        ref = str(row.get("reference") or "")
        safe_ref = sanitize_csv_cell(ref)
        if safe_ref != ref:
            sanitized_count += 1
        preview_lines.append(
            f"{safe_ref},{row.get('occurred_at')},{row.get('status')},"
            f"{row.get('amount_cents')},{row.get('currency')},{row.get('payment_gateway')}"
        )
    return CsvExportResult(
        row_count=len(rows),
        sanitized_formula_cells=sanitized_count,
        download_endpoint=build_report_export_endpoint(start_date, end_date),
        csv_preview_lines=preview_lines,
    )


async def handle_compose_workspace(actx: ActionExecutionContext) -> WorkspaceCompositionResult:
    requested_output = str(actx.parameters.get("requested_output") or "dashboard_view")
    return compose_workspace_contract(
        workflow_id=actx.workflow_id,
        objective=actx.objective,
        intent_type=actx.intent_type,
        time_label=actx.time_label,
        role=actx.user_ctx.role,
        requested_output=requested_output,
        upstream_artifacts=actx.upstream_artifacts,
    )


ACTION_HANDLERS: dict[str, ActionHandler] = {
    "query_transactions": handle_query_transactions,
    "get_transaction_details": handle_get_transaction_details,
    "analyze_failures": handle_analyze_failures,
    "analyze_failures_fallback": handle_analyze_failures_fallback,
    "compare_gateways": handle_compare_gateways,
    "get_affected_customers": handle_get_affected_customers,
    "query_customers": handle_query_customers,
    "get_customer_details": handle_get_customer_details,
    "analyze_customer_activity": handle_analyze_customer_activity,
    "query_products": handle_query_products,
    "rank_products": handle_rank_products,
    "compare_products": handle_compare_products,
    "calculate_revenue": handle_calculate_revenue,
    "get_revenue_trend": handle_get_revenue_trend,
    "generate_report": handle_generate_report,
    "export_report": handle_export_report,
    "compose_workspace": handle_compose_workspace,
}
