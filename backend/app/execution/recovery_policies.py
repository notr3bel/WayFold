import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from app.core.config import Settings
from app.execution.errors import ExecutionConflictError
from app.execution.failure_classifier import ClassifiedFailure
from app.workflows.definitions import ActionDefinition

SleepFn = Callable[[float], Awaitable[None]]
JitterFn = Callable[[float], float]

ALLOWED_WORKFLOW_TRANSITIONS: dict[str, frozenset[str]] = {
    "planned": frozenset({"awaiting_approval", "running", "cancelled", "rejected", "expired"}),
    "awaiting_approval": frozenset({"planned", "running", "cancelled", "rejected", "expired"}),
    "running": frozenset(
        {"completed", "partially_completed", "failed", "interrupted", "recovering", "cancelled"}
    ),
    "recovering": frozenset(
        {"completed", "partially_completed", "failed", "interrupted", "cancelled"}
    ),
    "interrupted": frozenset({"recovering", "running", "cancelled", "failed", "expired"}),
    "failed": frozenset({"recovering"}),
    "partially_completed": frozenset({"recovering"}),
    "completed": frozenset(),
    "cancelled": frozenset(),
    "rejected": frozenset(),
    "expired": frozenset(),
}

TERMINAL_WORKFLOW_STATUSES: frozenset[str] = frozenset(
    {"completed", "cancelled", "rejected", "expired"}
)

NON_RESUMABLE_ERROR_CODES: frozenset[str] = frozenset(
    {
        "AUTHORIZATION_DENIED",
        "AUTHENTICATION_FAILED",
        "PLAN_INTEGRITY_ERROR",
        "UNSUPPORTED_ACTION",
        "CONFLICTING_IDEMPOTENCY_KEY",
        "VALIDATION_FAILED",
        "RESOURCE_NOT_FOUND",
        "ARTIFACT_VERIFICATION_FAILED",
        "SIMULATED_PERMANENT_FAILURE",
        "INTERNAL_ERROR",
    }
)


def evaluate_recovery_eligibility(
    effective_status: str, error_code: str | None
) -> tuple[bool, str | None]:
    """Authoritative backend decision on whether a workflow run may be resumed."""
    if effective_status in TERMINAL_WORKFLOW_STATUSES:
        return False, f"Workflow in terminal status '{effective_status}' cannot be resumed."
    if effective_status == "interrupted":
        return True, None
    if effective_status in ("failed", "partially_completed"):
        if error_code in NON_RESUMABLE_ERROR_CODES:
            return (
                False,
                f"Permanent failure ({error_code}) cannot be resumed; start a fresh workflow instead.",
            )
        return True, None
    return False, f"Workflow in status '{effective_status}' is not eligible for resumption."


def validate_workflow_transition(current_status: str, target_status: str) -> None:
    """Enforce explicit workflow lifecycle state transitions."""
    allowed = ALLOWED_WORKFLOW_TRANSITIONS.get(current_status, frozenset())
    if target_status not in allowed:
        raise ExecutionConflictError(
            f"Illegal workflow state transition from '{current_status}' to '{target_status}'."
        )


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 3
    initial_backoff_ms: int = 250
    multiplier: float = 2.0
    max_backoff_ms: int = 2000
    max_jitter_ms: int = 100

    @classmethod
    def from_settings(cls, settings: Settings) -> "RetryPolicy":
        return cls(
            max_attempts=settings.RETRY_MAX_ATTEMPTS,
            initial_backoff_ms=settings.RETRY_INITIAL_BACKOFF_MS,
            multiplier=settings.RETRY_BACKOFF_MULTIPLIER,
            max_backoff_ms=settings.RETRY_MAX_BACKOFF_MS,
            max_jitter_ms=settings.RETRY_MAX_JITTER_MS,
        )


def default_jitter(max_jitter_ms: float) -> float:
    if max_jitter_ms <= 0:
        return 0.0
    return random.uniform(0.0, max_jitter_ms)  # noqa: S311


def compute_backoff_seconds(
    attempt: int,
    policy: RetryPolicy,
    *,
    retry_after_seconds: float | None = None,
    jitter_fn: JitterFn = default_jitter,
) -> float:
    """Compute bounded exponential backoff with jitter, honoring bounded Retry-After."""
    max_sec = policy.max_backoff_ms / 1000.0
    if retry_after_seconds is not None and retry_after_seconds > 0:
        return min(retry_after_seconds, max_sec)
    exp_ms = policy.initial_backoff_ms * (policy.multiplier ** max(0, attempt - 1))
    bounded_ms = min(float(policy.max_backoff_ms), exp_ms)
    jitter_ms = max(0.0, min(float(policy.max_jitter_ms), jitter_fn(float(policy.max_jitter_ms))))
    return min(max_sec, (bounded_ms + jitter_ms) / 1000.0)


def should_retry(
    classified: ClassifiedFailure,
    *,
    action: ActionDefinition,
    attempt: int,
    policy: RetryPolicy,
    deadline_monotonic: float,
    now_monotonic: float,
    cancellation_requested: bool = False,
) -> bool:
    """Determine deterministically whether another attempt is safe and permitted."""
    if cancellation_requested:
        return False
    if not classified.retryable:
        return False
    if not action.retry_safe:
        return False
    # Never blindly retry mutations unless idempotency guarantees safe replay
    if not action.is_read_only and not action.idempotent:
        return False
    effective_max = min(policy.max_attempts, action.max_attempts)
    if attempt >= effective_max:
        return False
    if now_monotonic >= deadline_monotonic:
        return False
    return True


async def async_sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)
