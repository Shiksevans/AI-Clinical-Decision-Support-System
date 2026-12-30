"""Simulation-only outcome payloads. Codes are descriptive, not clinical decisions."""
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, field_validator

from app.schemas.delivery import DeliveryInput


class OutcomeInput(DeliveryInput):
    fetus_id: UUID
    birth_order: int = Field(strict=True, ge=1, le=2147483647)
    birth_at: AwareDatetime
    outcome_code: str = Field(min_length=1, max_length=60)
    delivery_method_code: str | None = Field(default=None, min_length=1, max_length=60)
    birth_weight_g: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    recorded_by: str = Field(min_length=1, max_length=120)
    notes: str | None = Field(default=None, min_length=1)

    @field_validator("birth_at", mode="before")
    @classmethod
    def require_iso(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an ISO timestamp with UTC offset.")
        return value

    @field_validator("outcome_code", "delivery_method_code", "recorded_by", "notes")
    @classmethod
    def valid_text(cls, value):
        if value is not None and "\x00" in value:
            raise ValueError("Invalid text.")
        return value


class OutcomeView(BaseModel):
    fetus_id: UUID
    birth_order: int
    birth_at: AwareDatetime | None
    outcome_code: str | None
    delivery_method_code: str | None
    birth_weight_g: Decimal | None
    recorded_by: str
    notes: str | None
    id: UUID
    patient_id: UUID
    pregnancy_id: UUID
    delivery_id: UUID
    record_status: Literal["current"]
    simulation_only: Literal[True]
    created_at: AwareDatetime


class OutcomeList(BaseModel):
    simulation_only: Literal[True] = True
    delivery_id: UUID
    outcomes: list[OutcomeView]
