import secrets
import time
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock
from uuid import UUID

from app.core.exceptions import BadRequestError
from app.core.logging import get_logger
from app.core.security import CurrentContext
from app.intelligence.compiler import IntentCompiler
from app.intelligence.context_resolver import (
    TrustedWorkflowContext,
    apply_source_context,
    has_contextual_period_reference,
    load_trusted_source_context,
)
from app.intelligence.normalization import NormalizationResult
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.intent import ClarificationRequiredPayload, CompiledIntent
from app.schemas.workflow import IntentPlanResponse
from app.workflows.planner import DeterministicWorkflowPlanner

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ClarificationEntry:
    user_id: UUID
    organization_id: UUID
    original_objective: str
    compiled: CompiledIntent
    missing_field: str
    provider_model: str | None
    compiler_latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    expires_at: float
    source_context: TrustedWorkflowContext | None = None


class ClarificationStore:
    """Bounded, tenant- and user-scoped in-memory clarification state."""

    def __init__(self, max_entries: int = 1000, ttl_seconds: int = 900) -> None:
        self.max_entries = max_entries
        self.ttl_seconds = ttl_seconds
        self._entries: OrderedDict[str, ClarificationEntry] = OrderedDict()
        self._in_flight: set[str] = set()
        self._lock = Lock()

    def put(self, entry: ClarificationEntry) -> str:
        token = secrets.token_urlsafe(24)
        now = time.monotonic()
        with self._lock:
            # Prune expired entries that are not currently in flight
            expired = [
                k
                for k, v in self._entries.items()
                if v.expires_at <= now and k not in self._in_flight
            ]
            for k in expired:
                del self._entries[k]
            while len(self._entries) >= self.max_entries:
                evict_key = next(
                    (k for k in self._entries if k not in self._in_flight),
                    None,
                )
                if evict_key is None:
                    break
                del self._entries[evict_key]
            self._entries[token] = entry
        return token

    def claim_for_user(
        self, token: str, user_id: UUID, organization_id: UUID
    ) -> tuple[str, ClarificationEntry | None]:
        """Atomically validate ownership/expiry and mark a token in-flight without consuming it."""
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(token)
            if entry is None:
                return ("missing", None)
            # Strict cross-user and cross-tenant isolation
            if entry.user_id != user_id or entry.organization_id != organization_id:
                return ("missing", None)
            if token in self._in_flight:
                return ("in_flight", None)
            if entry.expires_at <= now:
                del self._entries[token]
                return ("missing", None)
            self._in_flight.add(token)
            return ("ok", entry)

    def consume(self, token: str) -> None:
        """Permanently consume a claimed clarification token after successful resolution."""
        with self._lock:
            self._in_flight.discard(token)
            self._entries.pop(token, None)

    def release_claim(self, token: str) -> None:
        """Release an in-flight claim on failure so the caller can retry until TTL expires."""
        now = time.monotonic()
        with self._lock:
            self._in_flight.discard(token)
            entry = self._entries.get(token)
            if entry is not None and entry.expires_at <= now:
                del self._entries[token]

    def pop_for_user(
        self, token: str, user_id: UUID, organization_id: UUID
    ) -> ClarificationEntry | None:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(token)
            if entry is None:
                return None
            if entry.expires_at <= now:
                del self._entries[token]
                return None
            # Strict cross-user and cross-tenant isolation
            if entry.user_id != user_id or entry.organization_id != organization_id:
                return None
            self._in_flight.discard(token)
            del self._entries[token]
            return entry


DEFAULT_CLARIFICATION_STORE = ClarificationStore()


class IntentService:
    """Orchestrates intent compilation, clarification, deterministic planning, and persistence."""

    def __init__(
        self,
        compiler: IntentCompiler,
        planner: DeterministicWorkflowPlanner,
        repo: WorkflowRepository,
        clarification_store: ClarificationStore = DEFAULT_CLARIFICATION_STORE,
    ) -> None:
        self.compiler = compiler
        self.planner = planner
        self.repo = repo
        self.clarification_store = clarification_store

    async def plan_objective(
        self,
        ctx: CurrentContext,
        objective: str,
        *,
        source_workflow_id: UUID | None = None,
        correlation_id: str | None = None,
    ) -> IntentPlanResponse:
        logger.info("intent_plan_received", objective_length=len(objective))
        source_context: TrustedWorkflowContext | None = None
        if source_workflow_id is not None:
            source_context = await load_trusted_source_context(self.repo, ctx, source_workflow_id)

        compiled_out = await self.compiler.compile_and_normalize(objective, ctx.organization_id)
        norm = compiled_out.normalization
        prov = compiled_out.provider_result

        return await self._finalize_normalization(
            ctx=ctx,
            norm=norm,
            original_objective=objective.strip(),
            compiled_raw=prov.intent if prov else None,
            provider_calls=1 if prov else 0,
            provider_model=prov.provider_model if prov else None,
            compiler_latency_ms=prov.latency_ms if prov else 0,
            input_tokens=prov.input_tokens if prov else None,
            output_tokens=prov.output_tokens if prov else None,
            correlation_id=correlation_id,
            source_context=source_context,
        )

    async def clarify_objective(
        self,
        ctx: CurrentContext,
        *,
        clarification_token: str,
        selected_value: str,
        correlation_id: str | None = None,
    ) -> IntentPlanResponse:
        status, entry = self.clarification_store.claim_for_user(
            clarification_token, ctx.user_id, ctx.organization_id
        )
        if status == "in_flight":
            raise BadRequestError("Clarification is already being processed. Please wait.")
        if status != "ok" or entry is None:
            raise BadRequestError("Clarification session expired or not found.")

        try:
            norm = await self.compiler.apply_clarification(
                entry.compiled,
                entry.missing_field,
                selected_value,
                ctx.organization_id,
            )
            response = await self._finalize_normalization(
                ctx=ctx,
                norm=norm,
                original_objective=entry.original_objective,
                compiled_raw=entry.compiled,
                provider_calls=1,
                provider_model=entry.provider_model,
                compiler_latency_ms=entry.compiler_latency_ms,
                input_tokens=entry.input_tokens,
                output_tokens=entry.output_tokens,
                correlation_id=correlation_id,
                source_context=entry.source_context,
            )
            await self.repo.session.commit()
        except BaseException:
            self.clarification_store.release_claim(clarification_token)
            raise

        self.clarification_store.consume(clarification_token)
        return response

    async def _finalize_normalization(
        self,
        *,
        ctx: CurrentContext,
        norm: NormalizationResult,
        original_objective: str,
        compiled_raw: CompiledIntent | None,
        provider_calls: int,
        provider_model: str | None,
        compiler_latency_ms: int,
        input_tokens: int | None,
        output_tokens: int | None,
        correlation_id: str | None,
        source_context: TrustedWorkflowContext | None = None,
    ) -> IntentPlanResponse:
        if (
            norm.status == "clarification_required"
            and norm.missing_field == "time_preset"
            and source_context is not None
            and compiled_raw is not None
            and has_contextual_period_reference(original_objective)
        ):
            norm = await self.compiler.apply_clarification(
                compiled_raw,
                "time_preset",
                "last_30_days",
                ctx.organization_id,
            )

        norm, provenance = apply_source_context(
            norm, original_objective, compiled_raw, source_context
        )
        if norm.status == "unsupported":
            await self.repo.record_planning_audit(
                ctx,
                action="workflow.plan_unsupported",
                correlation_id=correlation_id,
                metadata={"role": ctx.role.value},
            )
            return IntentPlanResponse(
                outcome="unsupported",
                message=(
                    "This objective requests actions outside Wayfold's supported capabilities."
                ),
                unsupported_capabilities=norm.unsupported_capabilities or [],
            )

        if norm.status == "clarification_required":
            if compiled_raw is None:
                raise BadRequestError("Clarification state unavailable.")
            token = self.clarification_store.put(
                ClarificationEntry(
                    user_id=ctx.user_id,
                    organization_id=ctx.organization_id,
                    original_objective=original_objective,
                    compiled=compiled_raw,
                    missing_field=norm.missing_field or "ranking_metric",
                    provider_model=provider_model,
                    compiler_latency_ms=compiler_latency_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    expires_at=time.monotonic() + self.clarification_store.ttl_seconds,
                    source_context=source_context,
                )
            )
            return IntentPlanResponse(
                outcome="clarification_required",
                message="Clarification is required before constructing a workflow plan.",
                clarification=ClarificationRequiredPayload(
                    clarification_token=token,
                    missing_field=norm.missing_field or "ranking_metric",
                    question=norm.question or "Please clarify your objective.",
                    choices=norm.choices or [],
                    original_objective=original_objective,
                ),
            )

        assert norm.intent is not None
        plan, denied_reasons = self.planner.build_plan(
            norm.intent,
            ctx,
            compiler_latency_ms=compiler_latency_ms,
            provider_calls=provider_calls,
            provider_model=provider_model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
        plan = plan.model_copy(
            update={
                "source_workflow_id": (
                    source_context.source_workflow_id if source_context else None
                ),
                "source_workflow_objective": (
                    source_context.source_objective if source_context else None
                ),
                "context_provenance": provenance,
            }
        )

        if plan.permission_outcome == "denied":
            await self.repo.record_planning_audit(
                ctx,
                action="workflow.plan_denied",
                correlation_id=correlation_id,
                metadata={
                    "intent_type": norm.intent.intent_type.value,
                    "role": ctx.role.value,
                    "denied_count": len(denied_reasons),
                },
            )
            return IntentPlanResponse(
                outcome="denied",
                message="Your role does not permit one or more actions in this workflow.",
                plan=plan,
                denied_reasons=denied_reasons,
            )

        await self.repo.create_workflow_plan(ctx, plan, correlation_id=correlation_id)
        logger.info(
            "workflow_plan_persisted",
            workflow_id=str(plan.workflow_id),
            action_count=len(plan.steps),
            planner_latency_ms=plan.diagnostics.planner_latency_ms,
        )
        return IntentPlanResponse(
            outcome="planned",
            message="Workflow plan compiled, validated, and persisted. Ready for execution.",
            plan=plan,
        )
