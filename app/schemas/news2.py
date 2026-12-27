from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class NEWS2Response(BaseModel):
    """Complete NEWS2 assessment response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID

    observation_id: UUID

    scoring_version: str

    oxygen_scale: int

    scale2_confirmed: bool

    age_at_assessment: int

    heart_rate_score: int

    respiratory_rate_score: int

    oxygen_saturation_score: int

    supplemental_oxygen_score: int

    systolic_bp_score: int

    temperature_score: int

    consciousness_score: int

    total_score: int

    component_scores: dict[str, int]

    three_point_fields: list[str]

    has_three_point_component: bool

    created_at: datetime


class NEWS2HistoryResponse(BaseModel):
    """Historical NEWS2 assessments."""

    patient_id: UUID

    returned_count: int

    assessments: list[NEWS2Response]


class NEWS2TrendPoint(BaseModel):
    """Individual data point for clinical trend charts."""

    observation_id: UUID

    recorded_at: datetime

    total_score: int

    three_point_fields: list[str]

    has_three_point_component: bool

    oxygen_scale: int

    scoring_version: str


class NEWS2TrendResponse(BaseModel):
    """Chronological NEWS2 trend information."""

    patient_id: UUID

    returned_count: int

    trends: list[NEWS2TrendPoint]