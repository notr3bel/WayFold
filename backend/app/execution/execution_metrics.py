from typing import Any


def build_observability_summary(
    *,
    planning_latency_ms: int | None,
    wall_clock_execution_ms: int,
    step_durations_ms: list[int],
    verification_latency_ms: int,
    recovery_latency_ms: int,
    retry_attempts: int,
    fallback_attempts: int,
    checkpoint_reuse_count: int,
    actual_db_operations: int,
    estimated_db_round_trips: int,
    token_usage: dict[str, Any] | None,
    outcome: str,
) -> dict[str, Any]:
    """Build bounded observability payload distinguishing wall-clock vs summed step times."""
    return {
        "planning_latency_ms": planning_latency_ms,
        "wall_clock_execution_ms": wall_clock_execution_ms,
        "sum_action_durations_ms": sum(step_durations_ms),
        "verification_latency_ms": verification_latency_ms,
        "recovery_latency_ms": recovery_latency_ms,
        "retry_attempts": retry_attempts,
        "fallback_attempts": fallback_attempts,
        "checkpoint_reuse_count": checkpoint_reuse_count,
        "actual_db_operations": actual_db_operations,
        "estimated_db_round_trips": estimated_db_round_trips,
        "token_usage": token_usage,
        "outcome": outcome,
    }
