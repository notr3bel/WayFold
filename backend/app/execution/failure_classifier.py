from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

import httpx
from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.db.base import utc_now
from app.execution.errors import ActionExecutionError, ActionTimeoutError, VerificationFailedError
from sqlalchemy.exc import DBAPIError, IntegrityError, OperationalError


class FailureCategory(StrEnum):
    TRANSIENT_TIMEOUT = "TRANSIENT_TIMEOUT"
    TRANSIENT_NETWORK = "TRANSIENT_NETWORK"
    RATE_LIMITED = "RATE_LIMITED"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    DATABASE_SERIALIZATION_CONFLICT = "DATABASE_SERIALIZATION_CONFLICT"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    AUTHORIZATION_DENIED = "AUTHORIZATION_DENIED"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    ARTIFACT_VERIFICATION_FAILED = "ARTIFACT_VERIFICATION_FAILED"
    UNSUPPORTED_ACTION = "UNSUPPORTED_ACTION"
    EXECUTION_CANCELLED = "EXECUTION_CANCELLED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


RETRYABLE_CATEGORIES: frozenset[FailureCategory] = frozenset(
    {
        FailureCategory.TRANSIENT_TIMEOUT,
        FailureCategory.TRANSIENT_NETWORK,
        FailureCategory.RATE_LIMITED,
        FailureCategory.DATABASE_UNAVAILABLE,
        FailureCategory.DATABASE_SERIALIZATION_CONFLICT,
    }
)


@dataclass(frozen=True, slots=True)
class ClassifiedFailure:
    category: FailureCategory
    error_code: str
    message: str
    retryable: bool
    action_id: str
    workflow_id: UUID
    step_key: str
    attempt: int
    correlation_id: str | None
    timestamp: datetime
    recovery_recommendation: str
    retry_after_seconds: float | None = None
    fallback_eligible: bool = False

    def to_metadata(self) -> dict[str, Any]:
        return {
            "category": self.category.value,
            "error_code": self.error_code,
            "message": self.message,
            "retryable": self.retryable,
            "action_id": self.action_id,
            "workflow_id": str(self.workflow_id),
            "step_key": self.step_key,
            "attempt": self.attempt,
            "correlation_id": self.correlation_id,
            "timestamp": self.timestamp.isoformat(),
            "recovery_recommendation": self.recovery_recommendation,
            "fallback_eligible": self.fallback_eligible,
        }


def _extract_pgcode(exc: DBAPIError) -> str | None:
    orig = getattr(exc, "orig", None)
    return getattr(orig, "pgcode", None) or getattr(orig, "sqlstate", None)


def classify_exception(
    exc: BaseException,
    *,
    action_id: str,
    workflow_id: UUID,
    step_key: str,
    attempt: int,
    correlation_id: str | None = None,
    now: datetime | None = None,
) -> ClassifiedFailure:
    """Deterministically classify an execution exception without leaking sensitive details."""
    ts = now or utc_now()

    if isinstance(exc, ActionTimeoutError | TimeoutError):
        msg = (
            exc.message
            if isinstance(exc, ActionTimeoutError)
            else f"Action '{action_id}' timed out."
        )
        return ClassifiedFailure(
            category=FailureCategory.TRANSIENT_TIMEOUT,
            error_code="ACTION_TIMEOUT",
            message=msg,
            retryable=True,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Retry boundedly with exponential backoff.",
        )

    if isinstance(exc, httpx.TimeoutException | httpx.ConnectError | ConnectionError):
        return ClassifiedFailure(
            category=FailureCategory.TRANSIENT_NETWORK,
            error_code="TRANSIENT_NETWORK",
            message=f"Transient network failure while executing '{action_id}'.",
            retryable=True,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Retry boundedly after network backoff.",
        )

    if isinstance(exc, VerificationFailedError):
        return ClassifiedFailure(
            category=FailureCategory.ARTIFACT_VERIFICATION_FAILED,
            error_code="ARTIFACT_VERIFICATION_FAILED",
            message=exc.message,
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Inspect action output invariants; do not retry automatically.",
        )

    if isinstance(exc, ActionExecutionError):
        code = exc.code.upper()
        if code in {"TRANSIENT_TIMEOUT", "SIMULATED_TRANSIENT_TIMEOUT", "ACTION_TIMEOUT"}:
            return ClassifiedFailure(
                category=FailureCategory.TRANSIENT_TIMEOUT,
                error_code=code,
                message=exc.message,
                retryable=True,
                action_id=action_id,
                workflow_id=workflow_id,
                step_key=step_key,
                attempt=attempt,
                correlation_id=correlation_id,
                timestamp=ts,
                recovery_recommendation="Retry boundedly with exponential backoff.",
            )
        if code in {"RATE_LIMITED", "HTTP_429"}:
            return ClassifiedFailure(
                category=FailureCategory.RATE_LIMITED,
                error_code="RATE_LIMITED",
                message=exc.message,
                retryable=True,
                action_id=action_id,
                workflow_id=workflow_id,
                step_key=step_key,
                attempt=attempt,
                correlation_id=correlation_id,
                timestamp=ts,
                recovery_recommendation="Honor bounded Retry-After backoff.",
            )
        if code == "SIMULATED_FALLBACK_TRIGGER":
            return ClassifiedFailure(
                category=FailureCategory.DATABASE_UNAVAILABLE,
                error_code=code,
                message=exc.message,
                retryable=False,
                action_id=action_id,
                workflow_id=workflow_id,
                step_key=step_key,
                attempt=attempt,
                correlation_id=correlation_id,
                timestamp=ts,
                recovery_recommendation="Use registered semantically compatible fallback action.",
                fallback_eligible=True,
            )
        if code in {"CONFLICTING_IDEMPOTENCY_KEY", "VALIDATION_FAILED", "INVALID_PARAMETERS"}:
            return ClassifiedFailure(
                category=FailureCategory.VALIDATION_FAILED,
                error_code=code,
                message=exc.message,
                retryable=False,
                action_id=action_id,
                workflow_id=workflow_id,
                step_key=step_key,
                attempt=attempt,
                correlation_id=correlation_id,
                timestamp=ts,
                recovery_recommendation="Fix parameters or create a new workflow plan.",
            )
        if code == "UNSUPPORTED_ACTION":
            return ClassifiedFailure(
                category=FailureCategory.UNSUPPORTED_ACTION,
                error_code=code,
                message=exc.message,
                retryable=False,
                action_id=action_id,
                workflow_id=workflow_id,
                step_key=step_key,
                attempt=attempt,
                correlation_id=correlation_id,
                timestamp=ts,
                recovery_recommendation="Replan using supported registry actions.",
            )
        return ClassifiedFailure(
            category=FailureCategory.INTERNAL_ERROR,
            error_code=code,
            message=exc.message,
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Review failure diagnostics; permanent failure.",
            fallback_eligible=(code == "EVIDENCE_UNAVAILABLE"),
        )

    if isinstance(exc, AuthorizationError):
        return ClassifiedFailure(
            category=FailureCategory.AUTHORIZATION_DENIED,
            error_code="AUTHORIZATION_DENIED",
            message=exc.message,
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Request appropriate role permissions; do not retry.",
        )

    if isinstance(exc, AuthenticationError):
        return ClassifiedFailure(
            category=FailureCategory.AUTHENTICATION_FAILED,
            error_code="AUTHENTICATION_FAILED",
            message=exc.message,
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Re-authenticate session and resume.",
        )

    if isinstance(exc, NotFoundError):
        return ClassifiedFailure(
            category=FailureCategory.RESOURCE_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            message=exc.message,
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Verify target resource exists before replanning.",
        )

    if isinstance(exc, IntegrityError):
        return ClassifiedFailure(
            category=FailureCategory.VALIDATION_FAILED,
            error_code="DATABASE_CONSTRAINT_VIOLATION",
            message="Database constraint prevented the operation.",
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Reconcile existing record or verify request parameters.",
        )

    if isinstance(exc, OperationalError):
        return ClassifiedFailure(
            category=FailureCategory.DATABASE_UNAVAILABLE,
            error_code="DATABASE_UNAVAILABLE",
            message="Database connection temporarily unavailable.",
            retryable=True,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Retry in a fresh database transaction after backoff.",
            fallback_eligible=True,
        )

    if isinstance(exc, DBAPIError):
        pgcode = _extract_pgcode(exc)
        lowered = str(getattr(exc, "orig", "")).lower()
        if pgcode in {"40001", "40P01"} or "deadlock" in lowered or "serialization" in lowered:
            return ClassifiedFailure(
                category=FailureCategory.DATABASE_SERIALIZATION_CONFLICT,
                error_code="DATABASE_SERIALIZATION_CONFLICT",
                message="Database serialization conflict occurred.",
                retryable=True,
                action_id=action_id,
                workflow_id=workflow_id,
                step_key=step_key,
                attempt=attempt,
                correlation_id=correlation_id,
                timestamp=ts,
                recovery_recommendation="Retry in a fresh database transaction after jittered backoff.",
            )
        return ClassifiedFailure(
            category=FailureCategory.INTERNAL_ERROR,
            error_code="DATABASE_ERROR",
            message="Database operation failed safely.",
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Inspect server logs using correlation ID.",
        )

    if isinstance(exc, ValueError):
        return ClassifiedFailure(
            category=FailureCategory.VALIDATION_FAILED,
            error_code="VALIDATION_FAILED",
            message="Action input validation failed.",
            retryable=False,
            action_id=action_id,
            workflow_id=workflow_id,
            step_key=step_key,
            attempt=attempt,
            correlation_id=correlation_id,
            timestamp=ts,
            recovery_recommendation="Correct action parameters and replan.",
        )

    return ClassifiedFailure(
        category=FailureCategory.INTERNAL_ERROR,
        error_code="INTERNAL_ERROR",
        message="Action execution failed safely.",
        retryable=False,
        action_id=action_id,
        workflow_id=workflow_id,
        step_key=step_key,
        attempt=attempt,
        correlation_id=correlation_id,
        timestamp=ts,
        recovery_recommendation="Inspect backend diagnostics with correlation ID.",
    )
