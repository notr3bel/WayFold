import calendar
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from app.core.exceptions import BadRequestError
from app.db.base import utc_now
from app.models.commerce import Customer, Product
from app.schemas.intent import (
    ClarificationChoice,
    CompiledIntent,
    IntentType,
    NormalizedIntent,
    OutputFormat,
    RelativeTimePreset,
    ResolvedEntityRef,
)
from app.services.dashboard_service import MAX_DATE_RANGE_DAYS
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

GATEWAY_ALIASES = {
    "paypulse": "PayPulse Gateway",
    "paypulse gateway": "PayPulse Gateway",
    "stripe": "StripeCore",
    "stripecore": "StripeCore",
    "adyen": "AdyenDirect",
    "adyendirect": "AdyenDirect",
    "braintree": "BraintreePro",
    "braintreepro": "BraintreePro",
}

PAYMENT_METHOD_ALIASES = {
    "card": "corporate_card",
    "corporate card": "corporate_card",
    "corporate_card": "corporate_card",
    "credit card": "corporate_card",
    "ach": "ach_transfer",
    "ach transfer": "ach_transfer",
    "ach_transfer": "ach_transfer",
    "wire": "wire_transfer",
    "wire transfer": "wire_transfer",
    "wire_transfer": "wire_transfer",
    "sepa": "sepa_debit",
    "sepa debit": "sepa_debit",
    "sepa_debit": "sepa_debit",
}


@dataclass(frozen=True, slots=True)
class NormalizationResult:
    status: str  # "normalized" | "clarification_required" | "unsupported"
    intent: NormalizedIntent | None = None
    missing_field: str | None = None
    question: str | None = None
    choices: list[ClarificationChoice] | None = None
    unsupported_capabilities: list[str] | None = None


def _parse_iso_date(raw: str, *, end_of_day: bool = False) -> datetime:
    cleaned = raw.strip()
    if len(cleaned) == 10:
        d = date.fromisoformat(cleaned)
        if end_of_day:
            return datetime(d.year, d.month, d.day, 23, 59, 59, 999999, tzinfo=UTC)
        return datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=UTC)
    dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def resolve_time_preset(
    preset: RelativeTimePreset | None,
    explicit_start: str | None,
    explicit_end: str | None,
    now: datetime,
) -> tuple[datetime, datetime, str]:
    now_utc = now.astimezone(UTC) if now.tzinfo else now.replace(tzinfo=UTC)
    effective = preset or RelativeTimePreset.LAST_30_DAYS

    if effective == RelativeTimePreset.TODAY:
        start = datetime(now_utc.year, now_utc.month, now_utc.day, 0, 0, 0, tzinfo=UTC)
        return start, now_utc, "Today (UTC)"

    if effective == RelativeTimePreset.YESTERDAY:
        y = now_utc.date() - timedelta(days=1)
        start = datetime(y.year, y.month, y.day, 0, 0, 0, tzinfo=UTC)
        end = datetime(y.year, y.month, y.day, 23, 59, 59, 999999, tzinfo=UTC)
        return start, end, "Yesterday (UTC)"

    if effective == RelativeTimePreset.LAST_7_DAYS:
        return now_utc - timedelta(days=7), now_utc, "Last 7 days"

    if effective == RelativeTimePreset.LAST_90_DAYS:
        return now_utc - timedelta(days=90), now_utc, "Last 90 days"

    if effective == RelativeTimePreset.THIS_MONTH:
        start = datetime(now_utc.year, now_utc.month, 1, 0, 0, 0, tzinfo=UTC)
        return start, now_utc, "Month to date (UTC)"

    if effective == RelativeTimePreset.PREVIOUS_CALENDAR_MONTH:
        if now_utc.month == 1:
            prev_year, prev_month = now_utc.year - 1, 12
        else:
            prev_year, prev_month = now_utc.year, now_utc.month - 1
        last_day = calendar.monthrange(prev_year, prev_month)[1]
        start = datetime(prev_year, prev_month, 1, 0, 0, 0, tzinfo=UTC)
        end = datetime(prev_year, prev_month, last_day, 23, 59, 59, 999999, tzinfo=UTC)
        return start, end, f"{start.strftime('%B %Y')} (UTC)"

    if effective == RelativeTimePreset.EXPLICIT or (
        preset is None and (explicit_start is not None or explicit_end is not None)
    ):
        start_raw = explicit_start.strip() if explicit_start else ""
        end_raw = explicit_end.strip() if explicit_end else ""
        if not start_raw or not end_raw:
            raise BadRequestError("Explicit date range requires both start and end dates")
        try:
            start = _parse_iso_date(start_raw, end_of_day=False)
            end = _parse_iso_date(end_raw, end_of_day=True)
        except ValueError as exc:
            raise BadRequestError("Invalid explicit date format in objective") from exc
        if start > end:
            raise BadRequestError("Start date must be earlier than or equal to end date")
        if (end - start) > timedelta(days=MAX_DATE_RANGE_DAYS):
            raise BadRequestError(f"Date range cannot exceed {MAX_DATE_RANGE_DAYS} days")
        return start, end, f"{start.date().isoformat()} to {end.date().isoformat()}"

    return now_utc - timedelta(days=30), now_utc, "Last 30 days"


class IntentNormalizer:
    """Deterministic post-compilation normalizer and tenant-scoped entity resolver."""

    def __init__(
        self,
        session: AsyncSession,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.session = session
        self.clock = clock

    async def normalize(
        self,
        compiled: CompiledIntent,
        organization_id: UUID,
    ) -> NormalizationResult:
        if compiled.intent_type == IntentType.UNSUPPORTED or compiled.unsupported_capabilities:
            caps = compiled.unsupported_capabilities or [
                "Requested operation is outside Wayfold's supported capabilities."
            ]
            return NormalizationResult(
                status="unsupported",
                unsupported_capabilities=caps,
            )

        if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
            field = compiled.clarification_field or "ranking_metric"
            question = compiled.clarification_question or "Please clarify your objective."
            choices = self._default_choices_for_field(field)
            return NormalizationResult(
                status="clarification_required",
                missing_field=field,
                question=question,
                choices=choices,
            )

        if not compiled.primary_objective.strip():
            raise BadRequestError("Objective cannot be empty or whitespace-only.")

        # Deterministic ambiguity checks (including compound sub-intents)
        requested_targets = list(dict.fromkeys(compiled.requested_capabilities))
        effective_targets = (
            requested_targets
            if compiled.intent_type == IntentType.COMPOUND_ANALYSIS and requested_targets
            else list(dict.fromkeys([compiled.intent_type, *requested_targets]))
        )
        if (
            any(
                t in (IntentType.PRODUCT_RANKING, IntentType.PRODUCT_COMPARISON)
                for t in effective_targets
            )
            and compiled.ranking_metric is None
        ):
            return NormalizationResult(
                status="clarification_required",
                missing_field="ranking_metric",
                question="Should products be ranked by revenue, units sold, or transaction count?",
                choices=self._default_choices_for_field("ranking_metric"),
            )

        if (
            IntentType.REPORT_GENERATION in effective_targets
            and compiled.report_type is None
            and compiled.time_preset is None
        ):
            return NormalizationResult(
                status="clarification_required",
                missing_field="report_type",
                question="What report type and reporting period should be used?",
                choices=self._default_choices_for_field("report_type"),
            )

        # Tenant-scoped bounded entity resolution
        resolved_customer: ResolvedEntityRef | None = None
        if compiled.customer_query:
            q_str = compiled.customer_query.strip()
            try:
                exact_cid = UUID(q_str)
                row = (
                    await self.session.execute(
                        select(Customer.id, Customer.name, Customer.email).where(
                            Customer.organization_id == organization_id,
                            Customer.id == exact_cid,
                        )
                    )
                ).first()
                rows = [row] if row else []
            except ValueError:
                pattern = f"%{q_str}%"
                rows = list(
                    (
                        await self.session.execute(
                            select(Customer.id, Customer.name, Customer.email)
                            .where(
                                Customer.organization_id == organization_id,
                                or_(Customer.name.ilike(pattern), Customer.email.ilike(pattern)),
                            )
                            .order_by(Customer.name.asc())
                            .limit(6)
                        )
                    ).all()
                )
            if len(rows) > 1:
                return NormalizationResult(
                    status="clarification_required",
                    missing_field="customer_id",
                    question=(
                        f"Multiple customers match '{compiled.customer_query}'. "
                        "Select the intended customer."
                    ),
                    choices=[
                        ClarificationChoice(
                            value=str(r.id),
                            label=r.name,
                            description=r.email,
                        )
                        for r in rows[:5]
                    ],
                )
            if len(rows) == 1:
                resolved_customer = ResolvedEntityRef(
                    id=rows[0].id, label=rows[0].name, entity_type="customer"
                )
            elif q_str and any(
                t in (IntentType.CUSTOMER_INSPECTION, IntentType.CUSTOMER_ACTIVITY_ANALYSIS)
                for t in effective_targets
            ):
                raise BadRequestError(f"No customer found matching '{q_str}'.")

        resolved_product: ResolvedEntityRef | None = None
        if compiled.product_query:
            pq_str = compiled.product_query.strip()
            try:
                exact_pid = UUID(pq_str)
                prow = (
                    await self.session.execute(
                        select(Product.id, Product.name, Product.sku).where(
                            Product.organization_id == organization_id,
                            Product.id == exact_pid,
                        )
                    )
                ).first()
                rows = [prow] if prow else []
            except ValueError:
                pattern = f"%{pq_str}%"
                rows = list(
                    (
                        await self.session.execute(
                            select(Product.id, Product.name, Product.sku)
                            .where(
                                Product.organization_id == organization_id,
                                or_(Product.name.ilike(pattern), Product.sku.ilike(pattern)),
                            )
                            .order_by(Product.name.asc())
                            .limit(6)
                        )
                    ).all()
                )
            if len(rows) > 1:
                return NormalizationResult(
                    status="clarification_required",
                    missing_field="product_id",
                    question=(
                        f"Multiple products match '{compiled.product_query}'. "
                        "Select the intended product."
                    ),
                    choices=[
                        ClarificationChoice(
                            value=str(r.id),
                            label=r.name,
                            description=r.sku,
                        )
                        for r in rows[:5]
                    ],
                )
            if len(rows) == 1:
                resolved_product = ResolvedEntityRef(
                    id=rows[0].id, label=rows[0].name, entity_type="product"
                )
            elif pq_str and any(
                t in (IntentType.PRODUCT_RANKING, IntentType.PRODUCT_COMPARISON)
                for t in effective_targets
            ):
                from app.intelligence.context_resolver import has_contextual_product_reference

                if not has_contextual_product_reference(pq_str):
                    raise BadRequestError(f"No product found matching '{pq_str}'.")

        now = self.clock()
        period_start, period_end, time_label = resolve_time_preset(
            compiled.time_preset,
            compiled.explicit_start_date,
            compiled.explicit_end_date,
            now,
        )

        gateway = None
        if compiled.payment_gateway:
            key = compiled.payment_gateway.strip().lower()
            gateway = GATEWAY_ALIASES.get(key, compiled.payment_gateway.strip())

        method = None
        if compiled.payment_method:
            key = compiled.payment_method.strip().lower()
            method = PAYMENT_METHOD_ALIASES.get(key, compiled.payment_method.strip())

        sub_intents = [
            cap
            for cap in dict.fromkeys(compiled.requested_capabilities)
            if cap != IntentType.CLARIFICATION_REQUIRED
        ]
        if compiled.intent_type != IntentType.COMPOUND_ANALYSIS:
            if not sub_intents:
                sub_intents = [compiled.intent_type]
            elif compiled.intent_type not in sub_intents:
                sub_intents.insert(0, compiled.intent_type)
        elif not sub_intents:
            return NormalizationResult(
                status="unsupported",
                unsupported_reason=(
                    "Unable to determine an executable workflow capability from the clarified objective."
                ),
            )

        # Canonicalize redundant sub-intents that are already satisfied by a primary capability
        if (
            IntentType.FAILURE_INVESTIGATION in sub_intents
            and compiled.include_affected_customers
            and not compiled.customer_query
            and IntentType.CUSTOMER_SEARCH in sub_intents
        ):
            sub_intents = [s for s in sub_intents if s != IntentType.CUSTOMER_SEARCH]

        if (
            IntentType.PRODUCT_COMPARISON in sub_intents
            and IntentType.PRODUCT_RANKING in sub_intents
        ):
            sub_intents = [s for s in sub_intents if s != IntentType.PRODUCT_RANKING]

        if (
            sub_intents == [IntentType.PRODUCT_RANKING]
            and "compar" in compiled.primary_objective.lower()
        ):
            sub_intents = [IntentType.PRODUCT_COMPARISON]

        requested_output = compiled.requested_output
        if compiled.intent_type == IntentType.REPORT_EXPORT:
            requested_output = OutputFormat.CSV_EXPORT
        elif compiled.intent_type == IntentType.REPORT_GENERATION:
            requested_output = OutputFormat.SUMMARY_REPORT

        normalized = NormalizedIntent(
            intent_type=compiled.intent_type,
            primary_objective=compiled.primary_objective.strip(),
            sub_intents=sub_intents,
            period_start=period_start,
            period_end=period_end,
            time_label=time_label,
            transaction_status=compiled.transaction_status,
            payment_gateway=gateway,
            payment_method=method,
            customer_query=compiled.customer_query,
            resolved_customer=resolved_customer,
            product_query=compiled.product_query,
            resolved_product=resolved_product,
            product_category=compiled.product_category,
            ranking_metric=compiled.ranking_metric,
            ranking_limit=compiled.ranking_limit,
            include_affected_customers=compiled.include_affected_customers,
            include_root_cause_evidence=compiled.include_root_cause_evidence,
            requested_output=requested_output,
            report_type=compiled.report_type
            or (
                "revenue_summary" if compiled.intent_type == IntentType.REPORT_GENERATION else None
            ),
        )
        return NormalizationResult(status="normalized", intent=normalized)

    @staticmethod
    def _default_choices_for_field(field: str) -> list[ClarificationChoice]:
        if field == "ranking_metric":
            return [
                ClarificationChoice(
                    value="revenue",
                    label="Revenue (USD)",
                    description="Rank by gross settled revenue",
                ),
                ClarificationChoice(
                    value="units_sold",
                    label="Units Sold",
                    description="Rank by total units purchased",
                ),
                ClarificationChoice(
                    value="transaction_count",
                    label="Transaction Count",
                    description="Rank by order volume",
                ),
            ]
        if field == "report_type":
            return [
                ClarificationChoice(
                    value="revenue_summary", label="Revenue Summary (Last 30 days)"
                ),
                ClarificationChoice(value="gateway_health", label="Gateway Health (Last 30 days)"),
                ClarificationChoice(
                    value="transaction_ledger", label="Transaction Ledger (Last 30 days)"
                ),
            ]
        if field == "time_preset":
            return [
                ClarificationChoice(value="last_7_days", label="Last 7 days"),
                ClarificationChoice(value="last_30_days", label="Last 30 days"),
                ClarificationChoice(
                    value="previous_calendar_month", label="Previous calendar month"
                ),
            ]
        return []
