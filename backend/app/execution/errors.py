from app.core.exceptions import AppException


class ExecutionError(AppException):
    """Base error for workflow execution failures."""


class PlanIntegrityError(ExecutionError):
    def __init__(self, message: str = "Workflow plan integrity check failed.") -> None:
        super().__init__(message, status_code=409, code="PLAN_INTEGRITY_ERROR")


class WorkflowExpiredError(ExecutionError):
    def __init__(self, message: str = "Workflow plan has expired.") -> None:
        super().__init__(message, status_code=409, code="WORKFLOW_EXPIRED")


class ApprovalRequiredError(ExecutionError):
    def __init__(
        self,
        message: str = "Workflow contains mutating actions and requires approval before execution.",
    ) -> None:
        super().__init__(message, status_code=409, code="APPROVAL_REQUIRED")


class ExecutionConflictError(ExecutionError):
    def __init__(
        self,
        message: str = "Workflow execution is already in progress or workflow is not executable.",
    ) -> None:
        super().__init__(message, status_code=409, code="EXECUTION_CONFLICT")


class ActionExecutionError(Exception):
    """Raised by an action handler when execution fails safely."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ActionTimeoutError(ActionExecutionError):
    def __init__(self, action_id: str, timeout_seconds: float) -> None:
        super().__init__(
            "ACTION_TIMEOUT",
            f"Action '{action_id}' exceeded timeout of {timeout_seconds:.1f}s.",
        )


class VerificationFailedError(ActionExecutionError):
    def __init__(self, action_id: str, reason: str) -> None:
        super().__init__(
            "VERIFICATION_FAILED",
            f"Postcondition verification failed for '{action_id}': {reason}",
        )
