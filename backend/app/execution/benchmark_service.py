from dataclasses import dataclass
from statistics import median
from typing import Any


def compute_interaction_reduction_pct(manual_interactions: int, intent_interactions: int) -> float:
    """Compute ((manual - intent) / manual) * 100 safely."""
    if manual_interactions <= 0:
        return 0.0
    return round(((manual_interactions - intent_interactions) / manual_interactions) * 100.0, 2)


def compute_percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 3)


@dataclass(frozen=True, slots=True)
class BenchmarkScenarioResult:
    scenario: str
    environment: str
    sample_size: int
    manual_interactions: int | None
    intent_interactions: int
    interaction_reduction_pct: float | None
    median_duration_ms: float
    p95_duration_ms: float
    median_planning_ms: float
    median_execution_ms: float
    correctness_rate_pct: float
    recovery_success_rate_pct: float | None
    duplicate_mutation_count: int
    notes: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "environment": self.environment,
            "sample_size": self.sample_size,
            "manual_interactions": self.manual_interactions,
            "intent_interactions": self.intent_interactions,
            "interaction_reduction_pct": self.interaction_reduction_pct,
            "median_duration_ms": self.median_duration_ms,
            "p95_duration_ms": self.p95_duration_ms,
            "median_planning_ms": self.median_planning_ms,
            "median_execution_ms": self.median_execution_ms,
            "correctness_rate_pct": self.correctness_rate_pct,
            "recovery_success_rate_pct": self.recovery_success_rate_pct,
            "duplicate_mutation_count": self.duplicate_mutation_count,
            "notes": self.notes,
        }


def summarize_durations(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    return round(float(median(values)), 3), compute_percentile(values, 95.0)
