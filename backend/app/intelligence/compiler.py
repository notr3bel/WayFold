import re
from dataclasses import dataclass
from uuid import UUID

from app.core.exceptions import BadRequestError
from app.intelligence.errors import ProviderUnavailableError
from app.intelligence.normalization import IntentNormalizer, NormalizationResult
from app.intelligence.provider import IntentProvider, ProviderCompileResult
from app.schemas.intent import CompiledIntent, IntentType
from pydantic import ValidationError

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
        # Strip placeholder CLARIFICATION_REQUIRED from requested_capabilities while
        # preserving real capabilities (including UNSUPPORTED for fail-closed handling).
        cleaned_capabilities = [
            cap
            for cap in (updated_data.get("requested_capabilities") or [])
            if cap != IntentType.CLARIFICATION_REQUIRED
            and cap != IntentType.CLARIFICATION_REQUIRED.value
        ]
        updated_data["requested_capabilities"] = cleaned_capabilities
        updated_data["clarification_field"] = None

        if missing_field == "ranking_metric":
            updated_data["ranking_metric"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                if len(cleaned_capabilities) > 1:
                    updated_data["intent_type"] = IntentType.COMPOUND_ANALYSIS
                elif len(cleaned_capabilities) == 1:
                    updated_data["intent_type"] = cleaned_capabilities[0]
                else:
                    updated_data["intent_type"] = IntentType.PRODUCT_COMPARISON
        elif missing_field == "report_type":
            if selected_value not in ("revenue_summary", "gateway_health", "transaction_ledger"):
                raise BadRequestError(
                    f"Invalid report_type clarification choice: '{selected_value}'."
                )
            updated_data["report_type"] = selected_value
            updated_data["requested_output"] = "summary_report"
            if not updated_data.get("time_preset"):
                updated_data["time_preset"] = "last_30_days"
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                if len(cleaned_capabilities) > 1:
                    updated_data["intent_type"] = IntentType.COMPOUND_ANALYSIS
                    if (
                        IntentType.REPORT_GENERATION not in cleaned_capabilities
                        and IntentType.REPORT_GENERATION.value not in cleaned_capabilities
                    ):
                        cleaned_capabilities.append(IntentType.REPORT_GENERATION)
                elif len(cleaned_capabilities) == 1 and cleaned_capabilities[0] in (
                    IntentType.UNSUPPORTED,
                    IntentType.UNSUPPORTED.value,
                ):
                    updated_data["intent_type"] = IntentType.UNSUPPORTED
                else:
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
                elif len(cleaned_capabilities) > 1:
                    updated_data["intent_type"] = IntentType.COMPOUND_ANALYSIS
                elif len(cleaned_capabilities) == 1:
                    updated_data["intent_type"] = cleaned_capabilities[0]
        elif missing_field == "customer_id":
            updated_data["customer_query"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                if len(cleaned_capabilities) > 1:
                    updated_data["intent_type"] = IntentType.COMPOUND_ANALYSIS
                elif len(cleaned_capabilities) == 1:
                    updated_data["intent_type"] = cleaned_capabilities[0]
                else:
                    updated_data["intent_type"] = IntentType.CUSTOMER_INSPECTION
        elif missing_field == "product_id":
            updated_data["product_query"] = selected_value
            if compiled.intent_type == IntentType.CLARIFICATION_REQUIRED:
                if len(cleaned_capabilities) > 1:
                    updated_data["intent_type"] = IntentType.COMPOUND_ANALYSIS
                elif len(cleaned_capabilities) == 1:
                    updated_data["intent_type"] = cleaned_capabilities[0]
                else:
                    updated_data["intent_type"] = IntentType.PRODUCT_SEARCH

        try:
            revalidated = CompiledIntent.model_validate(updated_data)
        except ValidationError as exc:
            raise BadRequestError("Invalid clarification option selected.") from exc
        return await self.normalizer.normalize(revalidated, organization_id)
