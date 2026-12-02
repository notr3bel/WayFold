import heapq
from dataclasses import dataclass

from app.core.exceptions import AppException
from app.schemas.workflow import WorkflowStepPlan
from app.workflows.registry import ActionRegistry
from fastapi import status


class GraphValidationError(AppException):
    def __init__(self, message: str) -> None:
        super().__init__(
            message=message,
            code="workflow_graph_invalid",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )


@dataclass(frozen=True, slots=True)
class ValidatedGraph:
    ordered_steps: list[WorkflowStepPlan]
    parallel_groups: list[list[str]]
    edge_count: int


def validate_and_toposort(
    steps: list[WorkflowStepPlan],
    registry: ActionRegistry,
    *,
    max_steps: int = 12,
    max_edges: int = 32,
) -> ValidatedGraph:
    """
    Validate DAG invariants and compute deterministic topological order + parallel waves.

    Time complexity: O(V log V + E) due to min-heap deterministic tie-breaking in Kahn's
    algorithm (where V = number of steps, E = number of dependency edges).
    Space complexity: O(V + E) for adjacency lists, in-degree map, and artifact sets.
    """
    if not steps:
        raise GraphValidationError("Workflow plan must contain at least one step.")
    if len(steps) > max_steps:
        raise GraphValidationError(
            f"Workflow exceeds maximum allowed steps ({len(steps)} > {max_steps})."
        )

    step_by_key: dict[str, WorkflowStepPlan] = {}
    original_index: dict[str, int] = {}
    for idx, step in enumerate(steps):
        if step.step_key in step_by_key:
            raise GraphValidationError(f"Duplicate step identifier: '{step.step_key}'.")
        if step.action_id not in registry:
            raise GraphValidationError(f"Unknown action identifier: '{step.action_id}'.")
        step_by_key[step.step_key] = step
        original_index[step.step_key] = idx

    adj: dict[str, list[str]] = {s.step_key: [] for s in steps}
    in_degree: dict[str, int] = {s.step_key: 0 for s in steps}
    edge_count = 0

    for step in steps:
        seen_deps: set[str] = set()
        for dep in step.depends_on:
            if dep == step.step_key:
                raise GraphValidationError(f"Self-dependency detected on step '{step.step_key}'.")
            if dep not in step_by_key:
                raise GraphValidationError(
                    f"Step '{step.step_key}' depends on missing step '{dep}'."
                )
            if dep in seen_deps:
                continue
            seen_deps.add(dep)
            adj[dep].append(step.step_key)
            in_degree[step.step_key] += 1
            edge_count += 1

    if edge_count > max_edges:
        raise GraphValidationError(
            f"Workflow exceeds maximum allowed dependency edges ({edge_count} > {max_edges})."
        )

    # Kahn's algorithm with deterministic min-heap tie-breaking
    heap: list[tuple[int, str]] = [
        (original_index[key], key) for key, deg in in_degree.items() if deg == 0
    ]
    heapq.heapify(heap)

    ordered_keys: list[str] = []
    while heap:
        _, key = heapq.heappop(heap)
        ordered_keys.append(key)
        for nxt in adj[key]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                heapq.heappush(heap, (original_index[nxt], nxt))

    if len(ordered_keys) != len(steps):
        raise GraphValidationError("Dependency cycle detected in workflow graph.")

    # Validate artifact producer/consumer compatibility along topological order
    available_artifacts: dict[str, set[str]] = {}
    for key in ordered_keys:
        step = step_by_key[key]
        action = registry.require(step.action_id)
        inherited: set[str] = set()
        for dep in step.depends_on:
            inherited |= available_artifacts[dep]

        for req_art in action.required_artifacts:
            if req_art not in inherited:
                raise GraphValidationError(
                    f"Step '{key}' ({step.action_id}) requires artifact '{req_art}' "
                    "which is not produced by its dependencies."
                )
        available_artifacts[key] = inherited | set(step.output_artifacts)

    # Compute parallelizable execution waves (level-by-level topological grouping)
    depth: dict[str, int] = {}
    for key in ordered_keys:
        deps = step_by_key[key].depends_on
        depth[key] = (max(depth[d] for d in deps) + 1) if deps else 0

    max_depth = max(depth.values(), default=0)
    parallel_groups: list[list[str]] = [[] for _ in range(max_depth + 1)]
    for key in ordered_keys:
        parallel_groups[depth[key]].append(key)

    ordered_steps: list[WorkflowStepPlan] = []
    for new_idx, key in enumerate(ordered_keys):
        s = step_by_key[key]
        ordered_steps.append(s.model_copy(update={"step_index": new_idx}))

    return ValidatedGraph(
        ordered_steps=ordered_steps,
        parallel_groups=parallel_groups,
        edge_count=edge_count,
    )
