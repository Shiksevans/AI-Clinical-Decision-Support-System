
"""Simulation-only maternity observation input schemas."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)


ShortText = Annotated[
    str,
    Field(min_length=1, max_length=120),
]


class MaternityInput(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        frozen=True,
        revalidate_instances="always",
    )


class MaternityReadingInput(MaternityInput):

    code: str = Field(
        min_length=1,
        max_length=80,
        pattern=r"^[a-z][a-z0-9_]*$",
    )

    revision: int = Field(
        default=1,
        strict=True,
        ge=1,
        le=2147483647,
    )

    unit: str = Field(
        min_length=1,
        max_length=30,
    )

    number_value: Decimal | None = Field(
        default=None,
        allow_inf_nan=False,
        max_digits=30,
        decimal_places=12,
    )

    text_value: str | None = Field(
        default=None,
        min_length=1,
        max_length=4000,
    )

    missing_reason: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )

    method: ShortText | None = None
    body_site: ShortText | None = None
    device: ShortText | None = None

    notes: str | None = Field(
        default=None,
        max_length=3000,
    )

    @field_validator("number_value", mode="before")
    @classmethod
    def reject_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError(
                "Boolean values are not numeric measurements."
            )
        return value

    @model_validator(mode="after")
    def validate_value_presence(self):

        supplied = sum(
            value is not None
            for value in (
                self.number_value,
                self.text_value,
                self.missing_reason,
            )
        )

        if supplied != 1:
            raise ValueError(
                "Supply exactly one numeric value, "
                "text value or missing reason."
            )

        return self


class MaternityPanelInput(MaternityInput):

    simulation_only: StrictBool

    subject_type: Literal["maternal", "fetal"]

    fetus_id: UUID | None = None

    recorded_by: ShortText

    setting: str = Field(
        min_length=1,
        max_length=100,
    )

    observed_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    notes: str | None = Field(
        default=None,
        max_length=3000,
    )

    readings: tuple[MaternityReadingInput, ...] = Field(
        min_length=1,
        max_length=200,
    )

    @field_validator("simulation_only")
    @classmethod
    def simulation_required(cls, value):
        if value is not True:
            raise ValueError(
                "Only simulation observations are accepted."
            )
        return value

    @model_validator(mode="after")
    def validate_panel(self):

        if self.subject_type == "maternal":
            if self.fetus_id is not None:
                raise ValueError(
                    "A maternal panel cannot contain a fetal ID."
                )

        elif self.subject_type == "fetal":
            if self.fetus_id is None:
                raise ValueError(
                    "A fetal panel requires a registered fetal ID."
                )

        if self.observed_at > datetime.now(timezone.utc):
            raise ValueError(
                "Observation time cannot be in the future."
            )

        codes = [item.code for item in self.readings]

        if len(codes) != len(set(codes)):
            raise ValueError(
                "Duplicate measurements are not permitted "
                "within one maternity panel."
            )

        return self
