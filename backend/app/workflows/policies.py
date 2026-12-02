from dataclasses import dataclass

from app.core.security import CurrentContext, OrgRole
from app.schemas.workflow import WorkflowStepPlan
from app.workflows.registry import ActionRegistry


@dataclass(frozen=True, slots=True)
class PolicyEvaluationResult:
    allowed: bool
    denied_reasons: tuple[str, ...]
    requires_approval: bool


class PolicyEngine:
    """Authoritative fail-closed RBAC policy validator for workflow plans."""

    def __init__(self, registry: ActionRegistry) -> None:
        self.registry = registry

    def evaluate_plan(
        self,
        ctx: CurrentContext,
        steps: list[WorkflowStepPlan],
    ) -> PolicyEvaluationResult:
        denied_reasons: list[str] = []
        requires_approval = False

        for step in steps:
            action = self.registry.get(step.action_id)
            if action is None:
                denied_reasons.append(f"Action '{step.action_id}' is not registered.")
                continue

            if ctx.role not in action.allowed_roles:
                denied_reasons.append(
                    f"Role '{ctx.role.value}' is not permitted to plan '{action.name}' ({action.action_id})."
                )

            if not action.is_read_only and ctx.role == OrgRole.VIEWER:
                requires_approval = True

        # Deduplicate while preserving deterministic order
        unique_reasons = tuple(dict.fromkeys(denied_reasons))
        return PolicyEvaluationResult(
            allowed=len(unique_reasons) == 0,
            denied_reasons=unique_reasons,
            requires_approval=requires_approval,
        )
