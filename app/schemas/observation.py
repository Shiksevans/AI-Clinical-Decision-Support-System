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

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    heart_rate: int = Field(
        ge=0,
        strict=True,
    )

    respiratory_rate: int = Field(
        ge=0,
        strict=True,
    )

    oxygen_saturation: int = Field(
        ge=0,
        le=100,
        strict=True,
    )

    systolic_bp: int = Field(
        ge=0,
        strict=True,
    )

    diastolic_bp: int = Field(
        ge=0,
        strict=True,
    )

    temperature_c: Decimal = Field(
        gt=0,
        lt=100,
        max_digits=4,
        decimal_places=1,
    )

    supplemental_oxygen: bool = Field(
        strict=True,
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

    postpartum: bool | None = Field(
        default=None,
        strict=True,
    )

    setting: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    eligible_adult_demo: bool = Field(
        default=False,
        strict=True,
    )

    calculate_ai: bool = Field(default=False, strict=True)

    calculate_news2: bool = Field(
        default=False,
        strict=True,
    )

    pregnant: bool | None = Field(
        default=None,
        strict=True,
    )

    oxygen_scale: int | None = Field(
        default=None,
        ge=1,
        le=2,
        strict=True,
    )

    scale2_confirmed: bool = Field(
        default=False,
        strict=True,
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
    def validate_observation(self):

        if self.systolic_bp < self.diastolic_bp:
            raise ValueError(
                "Systolic pressure cannot be lower "
                "than diastolic pressure."
            )

        if self.calculate_ai and not self.eligible_adult_demo:
            raise ValueError("AI requires explicit synthetic adult eligibility.")

        if self.calculate_news2:

            if not self.eligible_adult_demo:
                raise ValueError(
                    "Explicit demo eligibility is required."
                )

            if self.pregnant is not False:
                raise ValueError(
                    "Only confirmed non-pregnant "
                    "synthetic cases are supported."
                )

            if self.oxygen_scale is None:
                raise ValueError(
                    "An oxygen scale must be selected."
                )

            if (
                self.oxygen_scale == 2
                and not self.scale2_confirmed
            ):
                raise ValueError(
                    "Scale 2 requires explicit confirmation."
                )

        if (
            self.scale2_confirmed
            and self.oxygen_scale != 2
        ):
            raise ValueError(
                "Scale 2 confirmation requires Scale 2."
            )

        return self


class GeneratedAI(BaseModel):
    model_config = ConfigDict(from_attributes=True, allow_inf_nan=False)
    id: UUID
    model_version: str
    anomaly_score: float
    threshold: float
    flagged: bool
    simulation_only: Literal[True]



class HistoricalEligibility(BaseModel):
    """Original eligibility snapshot for a simulated observation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    observation_id: UUID
    age_years: int | None
    calendar_days: int | None
    population: str
    setting: str | None
    supported_setting: bool | None
    eligible_adult_demo: bool
    pregnant: bool | None
    postpartum: bool | None
    patient_active: bool
    ai_model_population_confirmed: bool
    documentation_eligible: bool
    adult_alerts_eligible: bool
    news2_eligible: bool
    ai_eligible: bool
    exclusion_reasons: dict[str, list[str]]
    policy_version: str
    simulation_only: bool
    evaluated_at: datetime


class HistoricalAssessment(BaseModel):
    """Stored eligibility and currently persisted assessment evidence."""

    context: HistoricalEligibility | None
    news2_saved: bool
    ai_saved: bool
    saved_alert_count: int = Field(ge=0)


class ObservationResponse(BaseModel):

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
    # Only populated by the creation request. Use AI history for later reads.
    scoring_at_creation: dict | None = None

    historical_assessment: HistoricalAssessment | None = None

    generated_ai_assessment: GeneratedAI | None = None


class ObservationListResponse(BaseModel):

    patient_id: UUID

    total: int
    page: int
    limit: int
    total_pages: int

    has_next: bool
    has_previous: bool

    observations: list[ObservationResponse]


class ObservationTrend(BaseModel):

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

    patient_id: UUID
    total: int
    trends: list[ObservationTrend]
