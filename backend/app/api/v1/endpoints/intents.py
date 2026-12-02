from functools import lru_cache

from app.api.v1.deps import get_current_context
from app.core.config import Settings, get_settings
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.intelligence.compiler import IntentCompiler
from app.intelligence.errors import ProviderUnavailableError
from app.intelligence.gemini_provider import GeminiIntentProvider
from app.intelligence.normalization import IntentNormalizer
from app.intelligence.provider import IntentProvider
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.intent import ClarifyIntentRequest, PlanIntentRequest
from app.schemas.workflow import ActionDefinitionSchema, IntentPlanResponse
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


def get_intent_provider(settings: Settings = Depends(get_settings)) -> IntentProvider:
    if not settings.GEMINI_API_KEY:
        raise ProviderUnavailableError("Gemini API key is not configured.")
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
    provider: IntentProvider = Depends(get_intent_provider),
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


@router.post("/plan", response_model=IntentPlanResponse)
async def plan_intent(
    payload: PlanIntentRequest,
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    service: IntentService = Depends(_get_intent_service),
) -> IntentPlanResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await service.plan_objective(ctx, payload.objective, correlation_id=correlation_id)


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
