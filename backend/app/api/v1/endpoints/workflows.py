import asyncio
import contextlib
import json
from typing import Any
from uuid import UUID

from app.api.v1.deps import get_current_context
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.core.security import CurrentContext, OrgRole
from app.db.session import get_db_session
from app.execution.executor import WorkflowExecutor
from app.models.organization import Organization
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.common import PaginatedResponse
from app.schemas.workflow import (
    AdaptiveWorkspaceResponse,
    ApproveWorkflowRequest,
    ExecuteWorkflowRequest,
    RejectWorkflowRequest,
    WorkflowApprovalResponse,
    WorkflowCancelResponse,
    WorkflowExecutionResponse,
    WorkflowListItem,
    WorkflowPlanDetail,
    WorkflowStatus,
)
from app.services.workflow_service import WorkflowService
from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/workflows", tags=["workflows"])


def _get_service(session: AsyncSession = Depends(get_db_session)) -> WorkflowService:
    return WorkflowService(WorkflowRepository(session))


def _get_executor(session: AsyncSession = Depends(get_db_session)) -> WorkflowExecutor:
    return WorkflowExecutor(session)


@router.get("", response_model=PaginatedResponse[WorkflowListItem])
async def list_workflows(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    status: WorkflowStatus | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: WorkflowService = Depends(_get_service),
) -> PaginatedResponse[WorkflowListItem]:
    return await service.list_workflows(
        ctx,
        page=page,
        page_size=page_size,
        search=search,
        status=status,
    )


@router.get("/{workflow_id}", response_model=WorkflowPlanDetail)
async def get_workflow_detail(
    workflow_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    service: WorkflowService = Depends(_get_service),
) -> WorkflowPlanDetail:
    return await service.get_workflow_detail(ctx, workflow_id)


@router.post("/{workflow_id}/cancel", response_model=WorkflowCancelResponse)
async def cancel_workflow(
    workflow_id: UUID,
    request: Request,
    ctx: CurrentContext = Depends(get_current_context),
    service: WorkflowService = Depends(_get_service),
) -> WorkflowCancelResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await service.cancel_workflow(ctx, workflow_id, correlation_id=correlation_id)


@router.post("/{workflow_id}/approve", response_model=WorkflowApprovalResponse)
async def approve_workflow(
    workflow_id: UUID,
    request: Request,
    payload: ApproveWorkflowRequest | None = Body(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> WorkflowApprovalResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await executor.approve_workflow(
        ctx,
        workflow_id,
        expected_digest=payload.plan_digest if payload else None,
        note=payload.note if payload else None,
        correlation_id=correlation_id,
    )


@router.post("/{workflow_id}/reject", response_model=WorkflowApprovalResponse)
async def reject_workflow(
    workflow_id: UUID,
    request: Request,
    payload: RejectWorkflowRequest | None = Body(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> WorkflowApprovalResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await executor.reject_workflow(
        ctx,
        workflow_id,
        reason=payload.reason if payload else None,
        correlation_id=correlation_id,
    )


@router.post("/{workflow_id}/execute", response_model=WorkflowExecutionResponse)
async def execute_workflow(
    workflow_id: UUID,
    request: Request,
    payload: ExecuteWorkflowRequest | None = Body(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> WorkflowExecutionResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await executor.execute_workflow(
        ctx,
        workflow_id,
        idempotency_key=payload.idempotency_key if payload else None,
        demo_fault_injection=payload.demo_fault_injection if payload else None,
        correlation_id=correlation_id,
    )


@router.post("/{workflow_id}/resume", response_model=WorkflowExecutionResponse)
async def resume_workflow(
    workflow_id: UUID,
    request: Request,
    payload: ExecuteWorkflowRequest | None = Body(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> WorkflowExecutionResponse:
    correlation_id = getattr(request.state, "correlation_id", None)
    return await executor.resume_workflow(
        ctx,
        workflow_id,
        demo_fault_injection=payload.demo_fault_injection if payload else None,
        correlation_id=correlation_id,
    )


@router.get("/capabilities/demo-faults")
async def get_demo_fault_capabilities(
    ctx: CurrentContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_db_session),
) -> dict[str, Any]:
    settings = get_settings()
    if not settings.ENABLE_DEMO_FAILURE_INJECTION or ctx.role != OrgRole.ADMIN:
        return {"enabled": False, "scenarios": []}
    org_slug = (
        await session.execute(
            select(Organization.slug).where(Organization.id == ctx.organization_id)
        )
    ).scalar_one_or_none()
    if org_slug != settings.DEMO_ORGANIZATION_SLUG:
        return {"enabled": False, "scenarios": []}
    return {
        "enabled": True,
        "scenarios": [
            "transient_timeout",
            "permanent_failure",
            "fallback_trigger",
            "simulated_interruption",
        ],
    }


@router.get("/{workflow_id}/execution", response_model=WorkflowExecutionResponse)
async def get_workflow_execution(
    workflow_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> WorkflowExecutionResponse:
    return await executor.get_execution_status(ctx, workflow_id)


@router.get("/{workflow_id}/results", response_model=WorkflowExecutionResponse)
async def get_workflow_results(
    workflow_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> WorkflowExecutionResponse:
    return await executor.get_execution_status(ctx, workflow_id)


@router.get("/{workflow_id}/workspace", response_model=AdaptiveWorkspaceResponse)
async def get_workflow_workspace(
    workflow_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> AdaptiveWorkspaceResponse:
    return await executor.get_adaptive_workspace(ctx, workflow_id)


@router.post("/{workflow_id}/execute/stream")
async def stream_execute_workflow(
    workflow_id: UUID,
    request: Request,
    payload: ExecuteWorkflowRequest | None = Body(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    executor: WorkflowExecutor = Depends(_get_executor),
) -> StreamingResponse:
    """Authenticated SSE stream emitting real workflow execution progress events."""
    correlation_id = getattr(request.state, "correlation_id", None)
    idempotency_key = payload.idempotency_key if payload else None
    demo_fault = payload.demo_fault_injection if payload else None
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue(maxsize=64)

    async def _push_event(ev: dict[str, Any]) -> None:
        if queue.full():
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
        await queue.put(ev)

    async def _run_execution() -> None:
        try:
            await _push_event(
                {
                    "sequence": 0,
                    "event_type": "workflow.accepted",
                    "workflow_id": str(workflow_id),
                    "status": "accepted",
                }
            )
            await executor.execute_workflow(
                ctx,
                workflow_id,
                idempotency_key=idempotency_key,
                demo_fault_injection=demo_fault,
                correlation_id=correlation_id,
                event_callback=_push_event,
            )
        except AppException as exc:
            await _push_event(
                {
                    "sequence": 999,
                    "event_type": "workflow.error",
                    "workflow_id": str(workflow_id),
                    "error_code": exc.code,
                    "error_message": exc.message,
                }
            )
        except Exception:
            await _push_event(
                {
                    "sequence": 999,
                    "event_type": "workflow.error",
                    "workflow_id": str(workflow_id),
                    "error_code": "EXECUTION_ERROR",
                    "error_message": "Workflow execution failed safely.",
                }
            )
        finally:
            if queue.full():
                queued: list[dict[str, Any] | None] = []
                while not queue.empty():
                    try:
                        queued.append(queue.get_nowait())
                    except asyncio.QueueEmpty:
                        break
                drop_idx = next(
                    (
                        i
                        for i, ev in enumerate(queued)
                        if ev is not None
                        and ev.get("event_type")
                        not in (
                            "workflow.error",
                            "workflow.execution_completed",
                            "workflow.completed",
                            "workflow.interrupted",
                        )
                    ),
                    0,
                )
                if queued:
                    queued.pop(drop_idx)
                for ev in queued:
                    queue.put_nowait(ev)
            queue.put_nowait(None)

    async def _event_generator():
        task = asyncio.create_task(_run_execution())
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=10.0)
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if item is None:
                    break
                yield f"event: {item.get('event_type', 'message')}\ndata: {json.dumps(item)}\n\n"
        finally:
            if not task.done():
                task.cancel()
            with contextlib.suppress(asyncio.CancelledError, TimeoutError, Exception):
                await asyncio.wait_for(task, timeout=2.0)

    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
