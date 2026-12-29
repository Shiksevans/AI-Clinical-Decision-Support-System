"""Read-only maternity observation response schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class HistoryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MaternityHistoricalReading(HistoryResponse):
    id: UUID
    code: str
    revision: int
    label: str
    category: str
    kind: Literal["number", "text"]
    unit: str
    number_value: Decimal | None
    text_value: str | None
    missing_reason: str | None
    method: str | None
    body_site: str | None
    device: str | None
    notes: str | None


class MaternityHistoricalPanel(HistoryResponse):
    panel_id: UUID
    patient_id: UUID
    pregnancy_id: UUID
    fetus_id: UUID | None
    subject_type: Literal["maternal", "fetal"]
    observed_at: datetime
    created_at: datetime
    recorded_by: str
    setting: str
    notes: str | None
    simulation_only: Literal[True]
    reading_count: int
    readings: list[MaternityHistoricalReading]


class MaternityHistoryPage(HistoryResponse):
    patient_id: UUID
    pregnancy_id: UUID
    fetus_id: UUID | None
    subject_type: Literal["maternal", "fetal"]
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    items: list[MaternityHistoricalPanel]


class MaternityTrendPoint(HistoryResponse):
    panel_id: UUID
    reading_id: UUID
    observed_at: datetime
    value: Decimal | None
    missing_reason: str | None


class MaternityTrendResponse(HistoryResponse):
    patient_id: UUID
    pregnancy_id: UUID
    fetus_id: UUID | None
    subject_type: Literal["maternal", "fetal"]
    code: str
    revision: int
    label: str
    unit: str
    total: int
    returned: int
    truncated: bool
    points: list[MaternityTrendPoint]
