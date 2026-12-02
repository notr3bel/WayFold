from uuid import UUID

from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.execution.executor import WorkflowExecutor
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.common import PaginatedResponse
from app.schemas.workflow import (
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
        correlation_id=correlation_id,
    )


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
