from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class IntentType(StrEnum):
    TRANSACTION_SEARCH = "TRANSACTION_SEARCH"
    TRANSACTION_INSPECTION = "TRANSACTION_INSPECTION"
    FAILURE_INVESTIGATION = "FAILURE_INVESTIGATION"
    GATEWAY_COMPARISON = "GATEWAY_COMPARISON"
    CUSTOMER_SEARCH = "CUSTOMER_SEARCH"
    CUSTOMER_INSPECTION = "CUSTOMER_INSPECTION"
    CUSTOMER_ACTIVITY_ANALYSIS = "CUSTOMER_ACTIVITY_ANALYSIS"
    PRODUCT_SEARCH = "PRODUCT_SEARCH"
    PRODUCT_RANKING = "PRODUCT_RANKING"
    PRODUCT_COMPARISON = "PRODUCT_COMPARISON"
    REVENUE_ANALYSIS = "REVENUE_ANALYSIS"
    REVENUE_TREND = "REVENUE_TREND"
    REPORT_GENERATION = "REPORT_GENERATION"
    REPORT_EXPORT = "REPORT_EXPORT"
    COMPOUND_ANALYSIS = "COMPOUND_ANALYSIS"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"
    UNSUPPORTED = "UNSUPPORTED"


class RelativeTimePreset(StrEnum):
    TODAY = "today"
    YESTERDAY = "yesterday"
    LAST_7_DAYS = "last_7_days"
    LAST_30_DAYS = "last_30_days"
    LAST_90_DAYS = "last_90_days"
    THIS_MONTH = "this_month"
    PREVIOUS_CALENDAR_MONTH = "previous_calendar_month"
    EXPLICIT = "explicit"


class RankingMetric(StrEnum):
    REVENUE = "revenue"
    UNITS_SOLD = "units_sold"
    TRANSACTION_COUNT = "transaction_count"
    AMOUNT = "amount"


class OutputFormat(StrEnum):
    WORKSPACE_VIEW = "workspace_view"
    SUMMARY_REPORT = "summary_report"
    CSV_EXPORT = "csv_export"


class CompiledIntent(BaseModel):
    """Constrained semantic intent compiled by the AI provider (untrusted until normalized)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    intent_type: IntentType
    primary_objective: str = Field(..., min_length=1, max_length=300)

    @field_validator("primary_objective")
    @classmethod
    def _validate_primary_objective(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("primary_objective must not be empty or whitespace-only.")
        return cleaned

    requested_capabilities: list[IntentType] = Field(default_factory=list, max_length=6)
    time_preset: RelativeTimePreset | None = None
    explicit_start_date: str | None = Field(default=None, max_length=32)
    explicit_end_date: str | None = Field(default=None, max_length=32)
    transaction_status: Literal["succeeded", "failed", "pending", "refunded"] | None = None
    payment_gateway: str | None = Field(default=None, max_length=64)
    payment_method: str | None = Field(default=None, max_length=40)
    customer_query: str | None = Field(default=None, max_length=120)
    product_query: str | None = Field(default=None, max_length=120)
    product_category: str | None = Field(default=None, max_length=80)
    ranking_metric: RankingMetric | None = None
    ranking_limit: int | None = Field(default=None, ge=1, le=50)
    include_affected_customers: bool = False
    include_root_cause_evidence: bool = False
    requested_output: OutputFormat = OutputFormat.WORKSPACE_VIEW
    report_type: Literal["revenue_summary", "transaction_ledger", "gateway_health"] | None = None
    clarification_question: str | None = Field(default=None, max_length=240)
    clarification_field: str | None = Field(default=None, max_length=64)
    unsupported_capabilities: list[str] = Field(default_factory=list, max_length=6)
    heuristic_confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class ResolvedEntityRef(BaseModel):
    id: UUID
    label: str
    entity_type: Literal["customer", "product"]


class NormalizedIntent(BaseModel):
    """Deterministically normalized intent bound to UTC boundaries and validated parameters."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    intent_type: IntentType
    primary_objective: str
    sub_intents: list[IntentType] = Field(default_factory=list)
    period_start: datetime
    period_end: datetime
    time_label: str
    transaction_status: Literal["succeeded", "failed", "pending", "refunded"] | None = None
    payment_gateway: str | None = None
    payment_method: str | None = None
    customer_query: str | None = None
    resolved_customer: ResolvedEntityRef | None = None
    product_query: str | None = None
    resolved_product: ResolvedEntityRef | None = None
    inherited_product_ids: list[UUID] = Field(default_factory=list, max_length=10)
    product_category: str | None = None
    ranking_metric: RankingMetric | None = None
    ranking_limit: int | None = None
    include_affected_customers: bool = False
    include_root_cause_evidence: bool = False
    requested_output: OutputFormat = OutputFormat.WORKSPACE_VIEW
    report_type: Literal["revenue_summary", "transaction_ledger", "gateway_health"] | None = None
    unsupported_capabilities: list[str] = Field(default_factory=list)


class ClarificationChoice(BaseModel):
    value: str
    label: str
    description: str | None = None


class ClarificationRequiredPayload(BaseModel):
    clarification_token: str
    missing_field: str
    question: str
    choices: list[ClarificationChoice] = Field(default_factory=list)
    original_objective: str


class PlanIntentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    objective: str = Field(..., min_length=3, max_length=500)
    source_workflow_id: UUID | None = None

    @field_validator("objective")
    @classmethod
    def _validate_objective(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3:
            raise ValueError("Objective must contain at least 3 non-whitespace characters.")
        if len(cleaned) > 500:
            raise ValueError("Objective must not exceed 500 characters.")
        return cleaned


class ClarifyIntentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clarification_token: str = Field(..., min_length=8, max_length=128)
    selected_value: str = Field(..., min_length=1, max_length=160)
