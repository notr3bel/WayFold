import math
from uuid import UUID

from app.core.exceptions import AuthorizationError, BadRequestError, NotFoundError
from app.core.security import CurrentContext, OrgRole
from app.repositories.workflow_repository import WorkflowRepository
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.workflow import (
    WorkflowCancelResponse,
    WorkflowListItem,
    WorkflowPlanDetail,
)


class WorkflowService:
    """Application service for persisted workflow plans."""

    def __init__(self, repo: WorkflowRepository) -> None:
        self.repo = repo

    async def list_workflows(
        self,
        ctx: CurrentContext,
        *,
        page: int = 1,
        page_size: int = 20,
        search: str | None = None,
        status: str | None = None,
    ) -> PaginatedResponse[WorkflowListItem]:
        items, total_items = await self.repo.list_workflows(
            ctx, page=page, page_size=page_size, search=search, status=status
        )
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        return PaginatedResponse(
            items=[WorkflowListItem(**row) for row in items],
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
            ),
        )

    async def get_workflow_detail(
        self, ctx: CurrentContext, workflow_id: UUID
    ) -> WorkflowPlanDetail:
        run = await self.repo.get_workflow(ctx, workflow_id)
        if run is None:
            raise NotFoundError("Workflow plan")
        if run.plan_json is None:
            raise NotFoundError("Workflow plan")
        detail = WorkflowPlanDetail.model_validate(run.plan_json)
        return detail.model_copy(
            update={"status": run.status, "approval_status": run.approval_status}
        )

    async def cancel_workflow(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        correlation_id: str | None = None,
    ) -> WorkflowCancelResponse:
        run = await self.repo.get_workflow(ctx, workflow_id)
        if run is None:
            raise NotFoundError("Workflow plan")
        if run.initiated_by != ctx.user_id and ctx.role != OrgRole.ADMIN:
            raise AuthorizationError("You do not have permission to cancel this workflow plan.")
        if run.status not in ("planned", "awaiting_approval"):
            raise BadRequestError(f"Workflow plan in status '{run.status}' cannot be cancelled.")

        run.status = "cancelled"
        await self.repo.record_planning_audit(
            ctx,
            action="workflow.plan_cancelled",
            resource_id=str(run.id),
            correlation_id=correlation_id,
            metadata={"role": ctx.role.value},
        )
        return WorkflowCancelResponse(
            id=run.id,
            status="cancelled",
            message="Workflow plan cancelled.",
        )
