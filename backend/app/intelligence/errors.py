from app.core.exceptions import AppException
from fastapi import status


class IntentCompilationError(AppException):
    """Base error for AI intent compilation failures."""


class ProviderTimeoutError(IntentCompilationError):
    def __init__(self) -> None:
        super().__init__(
            message="Intent compilation timed out. Please try again.",
            code="provider_timeout",
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        )


class ProviderRateLimitError(IntentCompilationError):
    def __init__(self) -> None:
        super().__init__(
            message="Intent compiler is temporarily rate-limited. Please retry shortly.",
            code="provider_rate_limited",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class ProviderUnavailableError(IntentCompilationError):
    def __init__(
        self,
        message: str = "Intent compiler service is currently unavailable.",
    ) -> None:
        super().__init__(
            message=message,
            code="provider_unavailable",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )


class MalformedProviderOutputError(IntentCompilationError):
    def __init__(self) -> None:
        super().__init__(
            message="Unable to parse a valid structured intent from your objective.",
            code="malformed_intent_output",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
