import json
from dataclasses import dataclass

from app.schemas.workflow import WorkflowStepPlan
from app.workflows.graph import validate_and_toposort
from app.workflows.registry import ActionRegistry


@dataclass(frozen=True, slots=True)
class OptimizationResult:
    steps: list[WorkflowStepPlan]
    original_action_count: int
    optimized_action_count: int
    eliminated_redundant_actions: int
    original_db_round_trips: int
    optimized_db_round_trips: int
    notes: list[str]


class WorkflowOptimizer:
    """
    Deterministic workflow optimizer.

    Eliminates duplicate read-only actions ONLY when their action_id, canonical
    normalized parameters, remapped upstream dependencies, input artifacts, and
    output artifacts are identical. Never merges non-read-only actions or
    eliminates authorization/verification/approval boundaries.
    """

    def __init__(self, registry: ActionRegistry) -> None:
        self.registry = registry

    def optimize(self, steps: list[WorkflowStepPlan]) -> OptimizationResult:
        validated = validate_and_toposort(
            steps,
            self.registry,
            max_steps=max(len(steps), 12),
            max_edges=max(sum(len(s.depends_on) for s in steps), 32),
        )
        ordered_steps = validated.ordered_steps
        original_count = len(ordered_steps)
        original_round_trips = sum(
            self.registry.require(s.action_id).estimated_db_round_trips for s in ordered_steps
        )

        canonical_map: dict[
            tuple[str, str, tuple[str, ...], tuple[str, ...], tuple[str, ...]], str
        ] = {}
        remap_keys: dict[str, str] = {}
        kept_steps: list[WorkflowStepPlan] = []
        notes: list[str] = []

        for step in ordered_steps:
            action = self.registry.require(step.action_id)
            remapped_deps = tuple(
                sorted(dict.fromkeys(remap_keys.get(dep, dep) for dep in step.depends_on))
            )

            if action.is_read_only:
                sig = (
                    step.action_id,
                    json.dumps(step.parameters, sort_keys=True, default=str),
                    remapped_deps,
                    tuple(sorted(step.input_artifacts)),
                    tuple(sorted(step.output_artifacts)),
                )
                existing_key = canonical_map.get(sig)
                if existing_key is not None:
                    remap_keys[step.step_key] = existing_key
                    notes.append(
                        f"Merged duplicate read-only '{step.action_id}' ({step.step_key} -> {existing_key})."
                    )
                    continue
                canonical_map[sig] = step.step_key

            kept_steps.append(step.model_copy(update={"depends_on": list(remapped_deps)}))

        optimized_count = len(kept_steps)
        optimized_round_trips = sum(
            self.registry.require(s.action_id).estimated_db_round_trips for s in kept_steps
        )
        eliminated = original_count - optimized_count
        if eliminated > 0:
            notes.append(
                f"Reduced estimated DB round trips from {original_round_trips} to {optimized_round_trips}."
            )

        return OptimizationResult(
            steps=kept_steps,
            original_action_count=original_count,
            optimized_action_count=optimized_count,
            eliminated_redundant_actions=eliminated,
            original_db_round_trips=original_round_trips,
            optimized_db_round_trips=optimized_round_trips,
            notes=notes,
        )
