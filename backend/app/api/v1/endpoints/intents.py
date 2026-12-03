from functools import lru_cache
from pathlib import Path

from app.api.v1.deps import get_current_context
from app.core.config import Settings, get_settings
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.intelligence.compiler import IntentCompiler
from app.intelligence.gemini_provider import GeminiIntentProvider
from app.intelligence.normalization import IntentNormalizer
from app.intelligence.provider import IntentProvider
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.benchmark import BenchmarkEvidenceBundle, ImpactEvidenceResponse
from app.schemas.intent import ClarifyIntentRequest, IntentType, PlanIntentRequest
from app.schemas.workflow import (
    ActionDefinitionSchema,
    IntelligenceStudioMetadataResponse,
    IntentPlanResponse,
    StudioCapabilityDomain,
    StudioCapabilityItem,
    StudioEngineMetadata,
)
from app.services.intent_service import IntentService
from app.workflows.planner import DeterministicWorkflowPlanner
from app.workflows.registry import DEFAULT_ACTION_REGISTRY
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/intents", tags=["intents"])


@lru_cache(maxsize=2)
def _cached_gemini_provider(
    api_key: str,
    model: str,
    timeout_seconds: float,
    max_retries: int,
    max_output_tokens: int,
    max_concurrency: int,
) -> GeminiIntentProvider:
    return GeminiIntentProvider(
        api_key=api_key,
        model=model,
        timeout_seconds=timeout_seconds,
        max_retries=max_retries,
        max_output_tokens=max_output_tokens,
        max_concurrency=max_concurrency,
    )


def get_intent_provider(settings: Settings = Depends(get_settings)) -> IntentProvider | None:
    if not settings.GEMINI_API_KEY:
        return None
    return _cached_gemini_provider(
        api_key=settings.GEMINI_API_KEY,
        model=settings.GEMINI_MODEL,
        timeout_seconds=settings.GEMINI_TIMEOUT_SECONDS,
        max_retries=settings.GEMINI_MAX_RETRIES,
        max_output_tokens=settings.GEMINI_MAX_OUTPUT_TOKENS,
        max_concurrency=settings.GEMINI_MAX_CONCURRENCY,
    )


def _get_intent_service(
    session: AsyncSession = Depends(get_db_session),
    provider: IntentProvider | None = Depends(get_intent_provider),
    settings: Settings = Depends(get_settings),
) -> IntentService:
    compiler = IntentCompiler(provider=provider, normalizer=IntentNormalizer(session))
    planner = DeterministicWorkflowPlanner(
        registry=DEFAULT_ACTION_REGISTRY,
        max_steps=settings.WORKFLOW_MAX_STEPS,
        max_edges=settings.WORKFLOW_MAX_EDGES,
    )
    return IntentService(
        compiler=compiler,
        planner=planner,
        repo=WorkflowRepository(session),
    )


@router.get("/capabilities", response_model=list[ActionDefinitionSchema])
async def list_capabilities(
    ctx: CurrentContext = Depends(get_current_context),
) -> list[ActionDefinitionSchema]:
    return [
        ActionDefinitionSchema(
            action_id=a.action_id,
            name=a.name,
            description=a.description,
            allowed_roles=sorted(a.allowed_roles, key=lambda r: r.value),
            risk_level=a.risk_level,
            is_read_only=a.is_read_only,
            required_artifacts=list(a.required_artifacts),
            produced_artifacts=list(a.produced_artifacts),
            execution_enabled=a.execution_enabled,
            estimated_db_round_trips=a.estimated_db_round_trips,
            supported_views=list(a.supported_views),
        )
        for a in DEFAULT_ACTION_REGISTRY.list_all()
        if ctx.role in a.allowed_roles
    ]


_ACTION_DOMAINS: dict[str, StudioCapabilityDomain] = {
    "query_transactions": "Transactions",
    "get_transaction_details": "Transactions",
    "analyze_failures": "Transactions",
    "analyze_failures_fallback": "Transactions",
    "compare_gateways": "Transactions",
    "get_affected_customers": "Customers",
    "query_customers": "Customers",
    "get_customer_details": "Customers",
    "analyze_customer_activity": "Customers",
    "query_products": "Products",
    "rank_products": "Products",
    "compare_products": "Products",
    "calculate_revenue": "Revenue analytics",
    "get_revenue_trend": "Revenue analytics",
    "generate_report": "Reports",
    "export_report": "Reports",
    "compose_workspace": "Workspace composition",
}


@router.get("/studio-metadata", response_model=IntelligenceStudioMetadataResponse)
async def get_studio_metadata(
    ctx: CurrentContext = Depends(get_current_context),
    settings: Settings = Depends(get_settings),
) -> IntelligenceStudioMetadataResponse:
    """Return non-sensitive engine configuration and role-evaluated capability metadata."""
    actions = DEFAULT_ACTION_REGISTRY.list_all()
    capabilities: list[StudioCapabilityItem] = []
    available_count = 0
    approval_count = 0

    for a in actions:
        allowed_sorted = sorted(a.allowed_roles, key=lambda r: r.value)
        available = ctx.role in a.allowed_roles
        if available:
            available_count += 1
        requires_approval = not a.is_read_only
        if requires_approval:
            approval_count += 1
        restriction_reason = (
            None
            if available
            else (
                f"Requires {', '.join(r.value for r in allowed_sorted)} role. "
                f"Current role '{ctx.role.value}' is not permitted to invoke this capability."
            )
        )
        capabilities.append(
            StudioCapabilityItem(
                action_id=a.action_id,
                name=a.name,
                description=a.description,
                domain=_ACTION_DOMAINS.get(a.action_id, "Workspace composition"),
                allowed_roles=allowed_sorted,
                available_for_current_role=available,
                restriction_reason=restriction_reason,
                risk_level=a.risk_level,
                is_read_only=a.is_read_only,
                requires_approval=requires_approval,
                required_artifacts=list(a.required_artifacts),
                produced_artifacts=list(a.produced_artifacts),
                supported_views=list(a.supported_views),
                estimated_db_round_trips=a.estimated_db_round_trips,
                idempotent=a.idempotent,
                retry_safe=a.retry_safe,
                max_attempts=a.max_attempts,
                fallback_action_id=a.fallback_action_id,
                execution_enabled=a.execution_enabled,
            )
        )

    executable_intents = [
        intent
        for intent in IntentType
        if intent not in (IntentType.CLARIFICATION_REQUIRED, IntentType.UNSUPPORTED)
    ]

    return IntelligenceStudioMetadataResponse(
        engine=StudioEngineMetadata(
            registered_action_count=len(actions),
            supported_intent_count=len(executable_intents),
            effective_role=ctx.role,
            max_workflow_steps=settings.WORKFLOW_MAX_STEPS,
            max_workflow_edges=settings.WORKFLOW_MAX_EDGES,
            execution_strategy=(
                "Topological wave DAG execution with bounded retries, registered fallbacks, "
                "and checkpoint resumption"
            ),
            approval_controlled_count=approval_count,
            available_action_count=available_count,
        ),
        capabilities=capabilities,
    )


_IMPACT_EVIDENCE_PATH = (
    Path(__file__).resolve().parents[5] / "docs" / "benchmarks" / "impact_evidence.json"
)
_FALLBACK_IMPACT_EVIDENCE_PATH = (
    Path(__file__).resolve().parents[4] / "docs" / "benchmarks" / "impact_evidence.json"
)


@router.get("/impact-evidence", response_model=ImpactEvidenceResponse)
async def get_impact_evidence(
    _ctx: CurrentContext = Depends(get_current_context),
) -> ImpactEvidenceResponse:
    """Return the validated, sanitized reproducible benchmark evidence bundle if present."""
    target_path = (
        _IMPACT_EVIDENCE_PATH if _IMPACT_EVIDENCE_PATH.is_file() else _FALLBACK_IMPACT_EVIDENCE_PATH
    )
    if not target_path.is_file():
        return ImpactEvidenceResponse(available=False, evidence=None)
    try:
        raw = target_path.read_text(encoding="utf-8")
        bundle = BenchmarkEvidenceBundle.model_validate_json(raw)
        return ImpactEvidenceResponse(available=True, evidence=bundle)
    except Exception:
        return ImpactEvidenceResponse(available=False, evidence=None)


@router.post("/plan", response_model=IntentPlanResponse)
async def plan_intent(
    payload: PlanIntentRequest,
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    service: IntentService = Depends(_get_intent_service),
) -> IntentPlanResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await service.plan_objective(
        ctx,
        payload.objective,
        source_workflow_id=payload.source_workflow_id,
        correlation_id=correlation_id,
    )


@router.post("/clarify", response_model=IntentPlanResponse)
async def clarify_intent(
    payload: ClarifyIntentRequest,
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    service: IntentService = Depends(_get_intent_service),
) -> IntentPlanResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await service.clarify_objective(
        ctx,
        clarification_token=payload.clarification_token,
        selected_value=payload.selected_value,
        correlation_id=correlation_id,
    )
