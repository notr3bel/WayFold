import re
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.core.exceptions import BadRequestError, NotFoundError
from app.core.security import CurrentContext
from app.intelligence.normalization import NormalizationResult
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.intent import CompiledIntent, IntentType, RelativeTimePreset
from app.schemas.workflow import ContextProvenanceItem, WorkflowPlanDetail

_EXPLICIT_TIME_RE = re.compile(
    r"\b("
    r"today|yesterday|this\s+month|previous\s+(?:calendar\s+)?month|last\s+month|"
    r"last\s+\d+\s+days|past\s+\d+\s+days|"
    r"last\s+(?:seven|thirty|ninety)\s+days|"
    r"\d{4}-\d{2}-\d{2}"
    r")\b",
    re.IGNORECASE,
)

_CONTEXTUAL_PERIOD_RE = re.compile(
    r"\b("
    r"(?:the\s+)?same\s+(?:reporting\s+)?period|"
    r"(?:that|this)\s+(?:reporting\s+)?period|"
    r"(?:the\s+)?same\s+timeframe|that\s+timeframe|"
    r"(?:the\s+)?same\s+date\s+range|(?:the\s+)?same\s+window"
    r")\b",
    re.IGNORECASE,
)

_CARDINAL_WORD_RE = r"(?:\d+|two|three|four|five|six|seven|eight|nine|ten)"

_CONTEXTUAL_PRODUCTS_RE = re.compile(
    rf"\b(?:"
    rf"(?:these|those)\s+(?:exact\s+)?(?:same\s+)?(?:{_CARDINAL_WORD_RE}\s+)?products"
    rf"|(?:the\s+)?(?:exact\s+)?same\s+(?:{_CARDINAL_WORD_RE}\s+)?products"
    rf"|the\s+exact\s+(?:{_CARDINAL_WORD_RE}\s+)?products"
    rf")\b",
    re.IGNORECASE,
)

_MAX_INHERITED_PRODUCTS = 10


@dataclass(frozen=True, slots=True)
class TrustedWorkflowContext:
    """Authoritative, backend-validated context retrieved from a persisted workflow."""

    source_workflow_id: UUID
    source_intent_type: IntentType
    source_objective: str
    source_status: str
    period_start: datetime
    period_end: datetime
    time_label: str
    payment_gateway: str | None = None
    product_ids: tuple[str, ...] = ()
    product_labels: tuple[str, ...] = ()


def _ensure_utc(dt: datetime) -> datetime:
    return dt.astimezone(UTC) if dt.tzinfo else dt.replace(tzinfo=UTC)


def has_contextual_period_reference(objective: str) -> bool:
    return bool(_CONTEXTUAL_PERIOD_RE.search(objective))


def has_contextual_product_reference(objective: str) -> bool:
    return bool(_CONTEXTUAL_PRODUCTS_RE.search(objective))


async def load_trusted_source_context(
    repo: WorkflowRepository,
    ctx: CurrentContext,
    source_workflow_id: UUID,
) -> TrustedWorkflowContext:
    """Retrieve and authorize source workflow context from persisted records."""
    run = await repo.get_workflow(ctx, source_workflow_id)
    if run is None or run.plan_json is None:
        raise NotFoundError("Source workflow")

    if run.status not in ("completed", "partially_completed"):
        raise BadRequestError(
            "Source workflow must be completed before continuing from its context."
        )

    plan = WorkflowPlanDetail.model_validate(run.plan_json)
    norm = plan.normalized_intent

    product_ids: list[str] = []
    product_labels: list[str] = []
    seen_ids: set[str] = set()

    for step in run.steps:
        if step.status != "succeeded" or not isinstance(step.output_json, dict):
            continue
        if step.action_name not in ("compare_products", "rank_products"):
            continue
        raw_items = step.output_json.get("items") or step.output_json.get("products") or []
        if not isinstance(raw_items, list):
            continue
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            pid = item.get("product_id")
            name = item.get("name")
            if pid and name:
                try:
                    pid_uuid = UUID(str(pid))
                except ValueError:
                    continue
                pid_str = str(pid_uuid)
                if pid_str not in seen_ids:
                    seen_ids.add(pid_str)
                    product_ids.append(pid_str)
                    product_labels.append(str(name)[:80])
                if len(product_ids) >= _MAX_INHERITED_PRODUCTS:
                    break
        if len(product_ids) >= _MAX_INHERITED_PRODUCTS:
            break

    return TrustedWorkflowContext(
        source_workflow_id=run.id,
        source_intent_type=norm.intent_type,
        source_objective=plan.objective[:160],
        source_status=run.status,
        period_start=_ensure_utc(norm.period_start),
        period_end=_ensure_utc(norm.period_end),
        time_label=norm.time_label,
        payment_gateway=norm.payment_gateway,
        product_ids=tuple(product_ids),
        product_labels=tuple(product_labels),
    )


def apply_source_context(
    norm: NormalizationResult,
    objective: str,
    compiled_raw: CompiledIntent | None,
    source_context: TrustedWorkflowContext | None,
) -> tuple[NormalizationResult, list[ContextProvenanceItem]]:
    """Apply deterministic context resolution rules and produce parameter provenance."""
    if norm.status != "normalized" or norm.intent is None:
        return norm, []

    intent = norm.intent
    provenance: list[ContextProvenanceItem] = []

    has_explicit_time_text = bool(_EXPLICIT_TIME_RE.search(objective)) or (
        compiled_raw is not None
        and compiled_raw.time_preset == RelativeTimePreset.EXPLICIT
        and bool(compiled_raw.explicit_start_date)
    )
    has_contextual_period = bool(_CONTEXTUAL_PERIOD_RE.search(objective))

    # 1. Explicit date/period in the new objective always takes priority
    if has_explicit_time_text:
        provenance.append(
            ContextProvenanceItem(
                field="reporting_period",
                label="Reporting period",
                value=intent.time_label,
                source="explicit",
            )
        )
    elif source_context is not None and (
        has_contextual_period or compiled_raw is None or compiled_raw.time_preset is None
    ):
        # 2. Inherit exact historical UTC reporting interval from validated source workflow
        intent = intent.model_copy(
            update={
                "period_start": source_context.period_start,
                "period_end": source_context.period_end,
                "time_label": source_context.time_label,
            }
        )
        provenance.append(
            ContextProvenanceItem(
                field="reporting_period",
                label="Reporting period",
                value=source_context.time_label,
                source="inherited",
                source_workflow_id=source_context.source_workflow_id,
                source_label=source_context.source_objective,
            )
        )
    else:
        provenance.append(
            ContextProvenanceItem(
                field="reporting_period",
                label="Reporting period",
                value=intent.time_label,
                source=(
                    "default"
                    if compiled_raw is None or compiled_raw.time_preset is None
                    else "explicit"
                ),
            )
        )

    # 3. Contextual product reference (e.g., "these products", "these exact same three products")
    raw_product_query = (
        compiled_raw.product_query.strip()
        if compiled_raw is not None and compiled_raw.product_query
        else ""
    )
    has_explicit_product_query = bool(
        raw_product_query and not _CONTEXTUAL_PRODUCTS_RE.search(raw_product_query)
    )
    if _CONTEXTUAL_PRODUCTS_RE.search(objective) and not has_explicit_product_query:
        if source_context is None or not source_context.product_ids:
            return (
                NormalizationResult(
                    status="unsupported",
                    unsupported_capabilities=[
                        "No verified product comparison set is available in the source context to resolve contextual product references."
                    ],
                ),
                [],
            )
        has_product_target = intent.intent_type in (
            IntentType.PRODUCT_COMPARISON,
            IntentType.PRODUCT_RANKING,
        ) or (
            intent.intent_type == IntentType.COMPOUND_ANALYSIS
            and any(
                sub in (IntentType.PRODUCT_COMPARISON, IntentType.PRODUCT_RANKING)
                for sub in intent.sub_intents
            )
        )
        if has_product_target:
            inherited_uuids = [
                UUID(pid) for pid in source_context.product_ids[:_MAX_INHERITED_PRODUCTS]
            ]
            intent = intent.model_copy(
                update={
                    "inherited_product_ids": inherited_uuids,
                    "ranking_limit": len(inherited_uuids),
                }
            )
            provenance.append(
                ContextProvenanceItem(
                    field="products",
                    label="Verified product set",
                    value=", ".join(source_context.product_labels),
                    source="inherited",
                    source_workflow_id=source_context.source_workflow_id,
                    source_label=source_context.source_objective,
                )
            )

    return NormalizationResult(status="normalized", intent=intent), provenance
