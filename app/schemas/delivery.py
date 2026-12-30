"""Simulation delivery API contracts."""
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class DeliveryInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @field_validator("started_at", "completed_at", mode="before", check_fields=False)
    @classmethod
    def iso_timestamp(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an ISO timestamp with a UTC offset.")
        return value


class DraftInput(DeliveryInput):
    recorded_by: str = Field(min_length=1, max_length=120)
    facility: str | None = Field(default=None, min_length=1, max_length=160)
    notes: str | None = Field(default=None, min_length=1)


class StartInput(DeliveryInput):
    started_at: AwareDatetime


class CompleteInput(DeliveryInput):
    completed_at: AwareDatetime


class DeliveryView(BaseModel):
    id: UUID
    patient_id: UUID
    pregnancy_id: UUID
    status: Literal["draft", "in_progress", "completed"]
    simulation_only: Literal[True]
    facility: str | None
    recorded_by: str
    notes: str | None
    started_at: AwareDatetime | None
    completed_at: AwareDatetime | None
    created_at: AwareDatetime
    updated_at: AwareDatetime
