from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class PatientCreate(BaseModel):
    """Validate incoming patient registration data."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        extra="forbid",
    )

    first_name: str = Field(
        min_length=1,
        max_length=100,
    )

    last_name: str = Field(
        min_length=1,
        max_length=100,
    )

    date_of_birth: date

    sex: Literal[
        "Male",
        "Female",
        "Other",
        "Unknown",
    ]

    phone_number: str | None = Field(
        default=None,
        min_length=7,
        max_length=25,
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
    def validate_date_of_birth(cls, value: date) -> date:
        if value > date.today():
            raise ValueError(
                "Date of birth cannot be in the future."
            )

        return value


class PatientResponse(BaseModel):
    """Complete patient information."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str

    first_name: str
    last_name: str
    full_name: str

    date_of_birth: date
    age: int
    sex: str

    phone_number: str | None
    blood_group: str | None

    allergies: str | None
    medical_history: str | None

    is_active: bool
    created_at: datetime
    updated_at: datetime


class PatientSummary(BaseModel):
    """Patient information displayed in search results."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    medical_record_number: str
    full_name: str
    age: int
    sex: str
    is_active: bool
    created_at: datetime


class PatientListResponse(BaseModel):
    """Paginated patient records."""

    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool
    patients: list[PatientSummary]