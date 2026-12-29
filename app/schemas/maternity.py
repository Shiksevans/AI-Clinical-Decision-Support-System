
"""Synthetic maternity registration schemas."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    model_validator,
)


class MaternityInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


PositiveCount = Annotated[
    int,
    Field(
        ge=1,
        le=2147483647,
        strict=True,
    ),
]

NonNegativeCount = Annotated[
    int,
    Field(
        ge=0,
        le=2147483647,
        strict=True,
    ),
]

Recorder = Annotated[
    str,
    Field(
        min_length=1,
        max_length=120,
    ),
]


class FetusInput(MaternityInput):

    fetus_number: PositiveCount

    identifier_label: str = Field(
        min_length=1,
        max_length=80,
    )

    identification_notes: str | None = Field(
        default=None,
        max_length=4000,
    )

    identified_on: date | None = None

    notes: str | None = Field(
        default=None,
        max_length=4000,
    )

    @model_validator(mode="after")
    def validate_date(self):

        if (
            self.identified_on is not None
            and self.identified_on > date.today()
        ):
            raise ValueError(
                "Fetal identification date cannot be in the future."
            )

        return self


def validate_fetuses(items):

    numbers = [
        item.fetus_number
        for item in items
    ]

    labels = [
        item.identifier_label.strip().casefold()
        for item in items
    ]

    if len(numbers) != len(set(numbers)):

        raise ValueError(
            "Duplicate fetal number."
        )

    if len(labels) != len(set(labels)):

        raise ValueError(
            "Duplicate fetal identification label."
        )

    if sorted(numbers) != list(
        range(1, len(numbers) + 1)
    ):

        raise ValueError(
            "Fetal numbers must start at one and be sequential."
        )


class PregnancyCreate(MaternityInput):

    simulation_only: StrictBool

    status: Literal[
        "active",
        "completed",
        "closed",
    ] = "active"

    last_menstrual_period: date | None = None

    estimated_due_date: date | None = None

    dating_method: str | None = Field(
        default=None,
        min_length=1,
        max_length=80,
    )

    dating_reference_date: date | None = None

    gestational_age_days_at_reference: (
        NonNegativeCount | None
    ) = None

    pregnancy_end_date: date | None = None

    gravidity: PositiveCount | None = None

    parity: NonNegativeCount | None = None

    fetal_count: PositiveCount | None = None

    care_facility: str | None = Field(
        default=None,
        min_length=1,
        max_length=160,
    )

    recorded_by: Recorder

    notes: str | None = Field(
        default=None,
        max_length=4000,
    )

    fetuses: list[FetusInput] = Field(
        default_factory=list,
    )

    @model_validator(mode="after")
    def validate_episode(self):

        if not self.simulation_only:

            raise ValueError(
                "Only synthetic records are supported."
            )

        today = date.today()

        lmp = self.last_menstrual_period
        end = self.pregnancy_end_date
        due = self.estimated_due_date
        reference = self.dating_reference_date

        if lmp and lmp > today:

            raise ValueError(
                "Last menstrual period cannot be in the future."
            )

        if reference and reference > today:

            raise ValueError(
                "Dating reference cannot be in the future."
            )

        if end and end > today:

            raise ValueError(
                "Pregnancy end date cannot be in the future."
            )

        if lmp and due and due <= lmp:

            raise ValueError(
                "Estimated due date must follow LMP."
            )

        if lmp and end and end < lmp:

            raise ValueError(
                "Pregnancy end precedes LMP."
            )

        if reference and lmp and reference < lmp:

            raise ValueError(
                "Dating reference precedes LMP."
            )

        if reference and end and reference > end:

            raise ValueError(
                "Dating reference follows pregnancy end."
            )

        if (
            (reference is None)
            != (
                self.gestational_age_days_at_reference
                is None
            )
        ):

            raise ValueError(
                "Reference date and gestational age "
                "must be supplied together."
            )

        if self.status == "active" and end:

            raise ValueError(
                "Active pregnancy cannot have an end date."
            )

        if self.status == "completed" and not end:

            raise ValueError(
                "Completed pregnancy requires an end date."
            )

        if (
            self.gravidity is not None
            and self.parity is not None
            and self.parity > self.gravidity
        ):

            raise ValueError(
                "Parity cannot exceed gravidity."
            )

        if self.fetuses:

            if self.status != "active":

                raise ValueError(
                    "Initial fetal registration is available "
                    "for active episodes only."
                )

            validate_fetuses(self.fetuses)

            if (
                self.fetal_count is not None
                and self.fetal_count != len(self.fetuses)
            ):

                raise ValueError(
                    "Fetal count differs from submitted identities."
                )

            for fetus in self.fetuses:

                if (
                    fetus.identified_on
                    and lmp
                    and fetus.identified_on < lmp
                ):

                    raise ValueError(
                        "Fetal identification precedes LMP."
                    )

        return self


class FetusRegistration(MaternityInput):

    simulation_only: StrictBool

    recorded_by: Recorder

    fetuses: list[FetusInput] = Field(
        min_length=1,
    )

    @model_validator(mode="after")
    def validate_registration(self):

        if not self.simulation_only:

            raise ValueError(
                "Only synthetic records are supported."
            )

        validate_fetuses(self.fetuses)

        return self


class FetusResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID
    pregnancy_id: UUID
    fetus_number: int
    identifier_label: str
    identification_notes: str | None
    status: str
    identified_on: date | None
    recorded_by: str
    notes: str | None
    simulation_only: bool
    created_at: datetime
    updated_at: datetime


class PregnancyResponse(BaseModel):

    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID
    patient_id: UUID
    status: str
    last_menstrual_period: date | None
    estimated_due_date: date | None
    dating_method: str | None
    dating_reference_date: date | None
    gestational_age_days_at_reference: int | None
    pregnancy_end_date: date | None
    gravidity: int | None
    parity: int | None
    fetal_count: int | None
    care_facility: str | None
    recorded_by: str
    notes: str | None
    simulation_only: bool
    created_at: datetime
    updated_at: datetime

    registered_fetal_count: int

    identity_status: Literal[
        "unknown",
        "pending",
        "complete",
        "mismatch",
    ]

    fetuses: list[FetusResponse]


class PregnancyHistory(BaseModel):

    patient_id: UUID
    total: int
    page: int
    limit: int
    has_next: bool
    pregnancies: list[PregnancyResponse]
