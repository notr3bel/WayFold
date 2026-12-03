from dataclasses import dataclass

from app.core.security import OrgRole
from app.schemas.workflow import RiskLevel

ALL_ROLES = frozenset({OrgRole.ADMIN, OrgRole.OPERATOR, OrgRole.ANALYST, OrgRole.VIEWER})
INVESTIGATION_AND_REPORT_ROLES = frozenset({OrgRole.ADMIN, OrgRole.OPERATOR, OrgRole.ANALYST})


@dataclass(frozen=True, slots=True)
class ActionDefinition:
    """Immutable definition of a registered application capability."""

    action_id: str
    name: str
    description: str
    allowed_roles: frozenset[OrgRole]
    risk_level: RiskLevel
    is_read_only: bool
    required_artifacts: tuple[str, ...]
    produced_artifacts: tuple[str, ...]
    estimated_db_round_trips: int
    idempotent: bool
    retry_safe: bool
    execution_enabled: bool
    supported_views: tuple[str, ...]
    timeout_seconds: float = 10.0
    max_attempts: int = 3
    fallback_action_id: str | None = None
    checkpoint_freshness_seconds: int = 3600
    verification_strategy: str = "schema_and_tenant_invariants"
