from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BenchmarkTimingMeasurement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_compile_ms: float | None = None
    planner_ms: float | None = None
    execution_ms: float | None = None
    verification_ms: float | None = None
    end_to_end_ms: float | None = None


class BenchmarkOptimizationEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original_action_count: int
    optimized_action_count: int
    deduplicated_actions: int
    estimated_db_round_trip_savings: int
    parallel_stages: int


class BenchmarkOutcomeComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comparable_to_manual: bool
    matched: bool | None = None
    checked_invariants: list[str] = Field(default_factory=list)
    notes: str = ""


class BenchmarkReliabilityObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    retry_attempts: int = 0
    recovered_count: int = 0
    fallback_activated: bool = False
    checkpoint_reused: bool = False
    duplicate_mutations: int = 0
    verification_status: str | None = None
    recovery_duration_ms: float | None = None


class BenchmarkScenarioEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario_id: str
    scenario_name: str
    category: Literal["workflow", "contextual", "recovery", "planner_microbenchmark"]
    sample_count: int
    warmup_excluded: bool = False
    manual_interactions: int | None = None
    intent_interactions: int | None = None
    interaction_reduction_pct: float | None = None
    manual_page_transitions: int | None = None
    intent_page_transitions: int | None = None
    timings: BenchmarkTimingMeasurement
    p95_end_to_end_ms: float | None = None
    optimization: BenchmarkOptimizationEstimate | None = None
    outcome: BenchmarkOutcomeComparison
    reliability: BenchmarkReliabilityObservation | None = None
    notes: str = ""


class BenchmarkEvidenceBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    benchmark_id: str
    source_commit: str
    generated_at_utc: str
    execution_mode: str
    dataset_description: str
    measurement_units: str = "milliseconds (ms)"
    methodology_notes: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    scenarios: list[BenchmarkScenarioEvidence] = Field(default_factory=list)


class ImpactEvidenceResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    available: bool
    evidence: BenchmarkEvidenceBundle | None = None
