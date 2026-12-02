from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

CANONICAL_CSV_EXPORT_PATH = "/api/v1/reports/export.csv"


def _to_utc_iso(value: Any, fallback: datetime) -> str:
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=UTC)
        return dt.isoformat()
    if isinstance(value, str) and value.strip():
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat()
    fb = fallback if fallback.tzinfo else fallback.replace(tzinfo=UTC)
    return fb.isoformat()


def build_report_export_endpoint(start_date: datetime, end_date: datetime) -> str:
    """Build the canonical, parameterized CSV export endpoint for a reporting period."""
    qs = urlencode(
        {
            "start_date": _to_utc_iso(start_date, start_date),
            "end_date": _to_utc_iso(end_date, end_date),
        }
    )
    return f"{CANONICAL_CSV_EXPORT_PATH}?{qs}"


def normalize_export_artifact(
    artifact: dict[str, Any],
    *,
    fallback_start: datetime,
    fallback_end: datetime,
) -> dict[str, Any]:
    """Reconstruct trusted canonical export URLs from validated period bounds on read."""
    art_type = artifact.get("artifact_type")
    if art_type not in ("report_record", "csv_export"):
        return artifact

    start_iso = _to_utc_iso(artifact.get("period_start"), fallback_start)
    end_iso = _to_utc_iso(artifact.get("period_end"), fallback_end)
    canonical = (
        f"{CANONICAL_CSV_EXPORT_PATH}?{urlencode({'start_date': start_iso, 'end_date': end_iso})}"
    )

    normalized = dict(artifact)
    if art_type == "report_record":
        normalized["export_endpoint"] = canonical
    elif art_type == "csv_export":
        normalized["download_endpoint"] = canonical
    return normalized
