
"""Dedicated maternity observation API contracts."""

from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)

from app.schemas.maternity_observation import (
    MaternityPanelInput,
)


class MaternityRecordingRequest(MaternityPanelInput):
    """An explicit timestamp is required for safe request retries."""

    observed_at: AwareDatetime = Field(...)


class MaternityRecordingResponse(BaseModel):
    """Receipt for a successfully saved or replayed observation."""

    model_config = ConfigDict(
        extra="forbid",
        from_attributes=True,
        frozen=True,
    )

    panel_id: UUID
    patient_id: UUID
    pregnancy_id: UUID
    fetus_id: UUID | None

    subject_type: Literal["maternal", "fetal"]

    observed_at: AwareDatetime

    reading_count: int = Field(
        ge=1,
        le=200,
    )

    simulation_only: Literal[True]

    created: bool
