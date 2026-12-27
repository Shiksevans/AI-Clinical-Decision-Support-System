from datetime import date
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class PatientUpdate(BaseModel):
    """Validate partial patient record updates."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    first_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    last_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )

    date_of_birth: date | None = None

    sex: Literal[
        "Male",
        "Female",
        "Other",
        "Unknown",
    ] | None = None

    phone_number: str | None = Field(
        default=None,
        max_length=16,
        pattern=r"^\+?[0-9]{7,15}$",
    )

    blood_group: Literal[
        "A+", "A-",
        "B+", "B-",
        "AB+", "AB-",
        "O+", "O-",
    ] | None = None

    allergies: str | None = Field(
        default=None,
        max_length=2000,
    )

    medical_history: str | None = Field(
        default=None,
        max_length=5000,
    )

    @field_validator("date_of_birth")
    @classmethod
    def validate_date_of_birth(
        cls,
        value: date | None,
    ) -> date | None:

        if value is not None and value > date.today():
            raise ValueError(
                "Date of birth cannot be in the future."
            )

        return value

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided."
            )

        required_fields = {
            "first_name",
            "last_name",
            "date_of_birth",
            "sex",
        }

        for field in required_fields:
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"{field} cannot be null."
                )

        return self