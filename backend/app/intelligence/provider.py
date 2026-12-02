from dataclasses import dataclass
from typing import Protocol

from app.schemas.intent import CompiledIntent


@dataclass(frozen=True, slots=True)
class ProviderCompileResult:
    intent: CompiledIntent
    provider_model: str
    latency_ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None


class IntentProvider(Protocol):
    """Abstraction over external AI or deterministic test intent compilers."""

    async def compile_intent(self, objective: str) -> ProviderCompileResult: ...
