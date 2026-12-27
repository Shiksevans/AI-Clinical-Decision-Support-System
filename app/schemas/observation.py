from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ObservationCreate(BaseModel):
    """Validate incoming clinical observations."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    heart_rate: int = Field(
        ge=0,
        strict=True,
        description="Heart rate in beats per minute",
    )

    respiratory_rate: int = Field(
        ge=0,
        strict=True,
        description="Breaths per minute",
    )

    oxygen_saturation: int = Field(
        ge=0,
        le=100,
        strict=True,
        description="Oxygen saturation percentage",
    )

    systolic_bp: int = Field(
        ge=0,
        strict=True,
        description="Systolic blood pressure in mmHg",
    )

    diastolic_bp: int = Field(
        ge=0,
        strict=True,
        description="Diastolic blood pressure in mmHg",
    )

    temperature_c: Decimal = Field(
        gt=0,
        lt=100,
        max_digits=4,
        decimal_places=1,
        description="Temperature in degrees Celsius",
    )

    supplemental_oxygen: bool = Field(
        strict=True,
        description="Whether supplemental oxygen is used",
    )

    consciousness: Literal[
        "A", "C", "V", "P", "U"
    ]

    notes: str | None = Field(
        default=None,
        max_length=3000,
    )

    recorded_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("recorded_at")
    @classmethod
    def validate_recorded_at(
        cls,
        value: datetime,
    ) -> datetime:

        if value.utcoffset() is None:
            raise ValueError(
                "Observation time must include a timezone."
            )

        if value > datetime.now(timezone.utc):
            raise ValueError(
                "Observation time cannot be in the future."
            )

        return value

    @model_validator(mode="after")
    def validate_blood_pressure(self):

        if self.systolic_bp < self.diastolic_bp:
            raise ValueError(
                "Systolic pressure cannot be lower "
                "than diastolic pressure."
            )

        return self


class ObservationResponse(BaseModel):
    """Complete clinical observation response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    patient_id: UUID

    heart_rate: int
    respiratory_rate: int
    oxygen_saturation: int

    systolic_bp: int
    diastolic_bp: int
    blood_pressure: str

    temperature_c: float
    supplemental_oxygen: bool
    consciousness: str

    notes: str | None

    recorded_at: datetime
    created_at: datetime


class ObservationListResponse(BaseModel):
    """Paginated clinical observation history."""

    patient_id: UUID

    total: int
    page: int
    limit: int
    total_pages: int

    has_next: bool
    has_previous: bool

    observations: list[ObservationResponse]


class ObservationTrend(BaseModel):
    """Clinical measurements for trend charts."""

    model_config = ConfigDict(from_attributes=True)

    recorded_at: datetime

    heart_rate: int
    respiratory_rate: int
    oxygen_saturation: int

    systolic_bp: int
    diastolic_bp: int

    temperature_c: float
    supplemental_oxygen: bool
    consciousness: str


class ObservationTrendResponse(BaseModel):
    """Chronologically ordered trend data."""

    patient_id: UUID
    total: int
    trends: list[ObservationTrend]