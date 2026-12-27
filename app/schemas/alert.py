from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


AlertSeverity = Literal[
    "LOW",
    "MODERATE",
    "HIGH",
    "CRITICAL",
]

AlertStatus = Literal[
    "OPEN",
    "ACKNOWLEDGED",
]


class AlertResponse(BaseModel):
    """Complete clinical alert response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID

    observation_id: UUID

    patient_id: UUID

    rule_code: str

    rule_version: str

    category: str

    severity: AlertSeverity

    title: str

    measurement: str

    measured_value: str

    unit: str | None

    trigger_condition: str

    explanation: str

    reference_source: str

    status: AlertStatus

    created_at: datetime

    acknowledged_at: datetime | None

    acknowledged_by: str | None

    is_acknowledged: bool


class AlertListResponse(BaseModel):
    """Paginated clinical alert records."""

    total: int

    page: int

    limit: int

    total_pages: int

    has_next: bool

    has_previous: bool

    alerts: list[AlertResponse]


class AlertAcknowledgement(BaseModel):
    """Synthetic reviewer information."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    acknowledged_by: str = Field(
        min_length=2,
        max_length=150,
        description="Synthetic reviewer identifier",
    )


class AlertSummaryResponse(BaseModel):
    """Dashboard alert statistics."""

    total_alerts: int

    open_alerts: int

    acknowledged_alerts: int

    critical_alerts: int

    high_alerts: int

    moderate_alerts: int

    low_alerts: int

    patients_with_open_alerts: int

    alerts_last_24_hours: int