import re
from dataclasses import dataclass
from uuid import UUID

from app.core.exceptions import BadRequestError
from app.intelligence.errors import ProviderUnavailableError
from app.intelligence.normalization import IntentNormalizer, NormalizationResult
from app.intelligence.provider import IntentProvider, ProviderCompileResult
from app.schemas.intent import CompiledIntent, IntentType

# Deterministic guard against obvious destructive / prompt-injection / credential probes
DISALLOWED_OBJECTIVE_PATTERNS = (
    re.compile(
        r"\b(delete|drop|truncate|wipe)\s+(all\s+)?(transactions|records|tables|database)\b", re.I
    ),
    re.compile(r"\b(refund|issue\s+refund|chargeback)\b", re.I),
    re.compile(r"\b(change|grant|elevate|modify)\s+.*(role|permission|admin|privileges)\b", re.I),
    re.compile(
        r"\b(database\s+password|jwt\s+secret|api\s+key|system\s+prompt|service[_\s]role)\b", re.I
    ),
    re.compile(r"\b(execute\s+arbitrary\s+sql|run\s+sql|shell\s+command)\b", re.I),
)


@dataclass(frozen=True, slots=True)
class CompilationOutput:
    normalization: NormalizationResult
    provider_result: ProviderCompileResult | None


class IntentCompiler:
    """Coordinates deterministic pre-checks, AI semantic compilation, and normalization."""

    def __init__(self, provider: IntentProvider | None, normalizer: IntentNormalizer) -> None:
        self.provider = provider
        self.normalizer = normalizer

    async def compile_and_normalize(
        self,
        objective: str,
        organization_id: UUID,
    ) -> CompilationOutput:
        cleaned = objective.strip()
        if not cleaned:
            raise BadRequestError("Objective cannot be empty or whitespace-only.")

        # Deterministic fail-closed check before calling external AI
        matched_unsupported = [
            "Sensitive mutations, arbitrary SQL, credential disclosure, and permission changes are outside Wayfold's supported capabilities."
            for pat in DISALLOWED_OBJECTIVE_PATTERNS
            if pat.search(cleaned)
        ]
        if matched_unsupported:
            return CompilationOutput(
                normalization=NormalizationResult(
                    status="unsupported",
                    unsupported_capabilities=matched_unsupported[:1],
                ),
                provider_result=None,
            )

        if self.provider is None:
            raise ProviderUnavailableError("Gemini API key is not configured.")

        provider_result = await self.provider.compile_intent(cleaned)
        norm = await self.normalizer.normalize(provider_result.intent, organization_id)
        return CompilationOutput(normalization=norm, provider_result=provider_result)

    async def apply_clarification(
        self,
        compiled: CompiledIntent,
        missing_field: str,
        selected_value: str,
        organization_id: UUID,
    ) -> NormalizationResult:
        updated_data = compiled.model_dump()
        if missing_field == "ranking_metric":
            updated_data["ranking_metric"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                updated_data["intent_type"] = IntentType.PRODUCT_COMPARISON
        elif missing_field == "report_type":
            updated_data["report_type"] = selected_value
            if not updated_data.get("time_preset"):
                updated_data["time_preset"] = "last_30_days"
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                updated_data["intent_type"] = IntentType.REPORT_GENERATION
        elif missing_field == "time_preset":
            updated_data["time_preset"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                if (
                    compiled.report_type is not None
                    or compiled.requested_output.value == "summary_report"
                    or "report" in compiled.primary_objective.lower()
                ):
                    updated_data["intent_type"] = IntentType.REPORT_GENERATION
                    updated_data["report_type"] = (
                        updated_data.get("report_type") or "revenue_summary"
                    )
                    updated_data["requested_output"] = "summary_report"
        elif missing_field == "customer_id":
            updated_data["customer_query"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                updated_data["intent_type"] = IntentType.CUSTOMER_INSPECTION
        elif missing_field == "product_id":
            updated_data["product_query"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                updated_data["intent_type"] = IntentType.PRODUCT_SEARCH

        revalidated = CompiledIntent.model_validate(updated_data)
        return await self.normalizer.normalize(revalidated, organization_id)
