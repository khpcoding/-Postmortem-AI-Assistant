"""Read and validate the incident input file."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

REQUIRED_FIELDS = (
    "title",
    "date",
    "severity",
    "notes",
)


class IncidentParseError(ValueError):
    """Raised when the incident file is missing or malformed."""


@dataclass
class Incident:
    """Structured representation of a single incident input file."""

    title: str
    date: str
    severity: str
    notes: str
    start_time: str = ""
    end_time: str = ""
    affected_services: list[str] = field(default_factory=list)
    owner_team: str = ""
    detected_by: str = ""
    detection_method: str = ""
    customer_reported: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def duration(self) -> str:
        """Best-effort incident duration derived from start/end time."""
        if not self.start_time or not self.end_time:
            return ""
        try:
            from datetime import datetime

            fmt = "%H:%M"
            start = datetime.strptime(self.start_time, fmt)
            end = datetime.strptime(self.end_time, fmt)
            minutes = int((end - start).total_seconds() // 60)
            if minutes < 0:
                return ""
            hours, mins = divmod(minutes, 60)
            if hours:
                return f"{hours}h {mins}m"
            return f"{mins}m"
        except ValueError:
            return ""


_KNOWN = {
    "title",
    "date",
    "severity",
    "notes",
    "start_time",
    "end_time",
    "affected_services",
    "owner_team",
    "detected_by",
    "detection_method",
    "customer_reported",
}


def _normalize(value: Any) -> Any:
    """Coerce YAML scalars into the simple types the template expects."""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return value


def parse_incident(path: str | Path) -> Incident:
    """Load an incident YAML file and return a validated :class:`Incident`."""
    path = Path(path)
    if not path.exists():
        raise IncidentParseError(f"Input file not found: {path}")

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise IncidentParseError(f"Could not parse YAML: {exc}") from exc

    if not isinstance(raw, dict):
        raise IncidentParseError("Input file must contain a YAML mapping at the top level.")

    missing = [f for f in REQUIRED_FIELDS if not raw.get(f)]
    if missing:
        raise IncidentParseError(f"Missing required field(s): {', '.join(missing)}")

    services = raw.get("affected_services") or []
    if isinstance(services, str):
        services = [s.strip() for s in services.split(",") if s.strip()]

    extra = {k: v for k, v in raw.items() if k not in _KNOWN}

    return Incident(
        title=str(raw["title"]).strip(),
        date=str(raw["date"]).strip(),
        severity=str(raw["severity"]).strip(),
        notes=str(raw["notes"]).strip(),
        start_time=str(raw.get("start_time", "")).strip(),
        end_time=str(raw.get("end_time", "")).strip(),
        affected_services=[str(s).strip() for s in services],
        owner_team=str(raw.get("owner_team", "")).strip(),
        detected_by=str(raw.get("detected_by", "")).strip(),
        detection_method=str(raw.get("detection_method", "")).strip(),
        customer_reported=str(_normalize(raw.get("customer_reported", ""))).strip(),
        extra=extra,
    )
