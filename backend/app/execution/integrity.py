import hashlib
import json

from app.schemas.workflow import WorkflowPlanDetail


def compute_plan_digest(plan: WorkflowPlanDetail) -> str:
    """Compute canonical SHA-256 digest of a workflow plan's executable structure."""
    canonical_payload = {
        "workflow_id": str(plan.workflow_id),
        "organization_id": str(plan.organization_id),
        "plan_version": plan.plan_version,
        "objective": plan.objective,
        "requires_approval": plan.requires_approval,
        "steps": [
            {
                "step_key": s.step_key,
                "step_index": s.step_index,
                "action_id": s.action_id,
                "parameters": s.parameters,
                "depends_on": s.depends_on,
                "input_artifacts": s.input_artifacts,
                "output_artifacts": s.output_artifacts,
            }
            for s in plan.steps
        ],
    }
    encoded = json.dumps(canonical_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
