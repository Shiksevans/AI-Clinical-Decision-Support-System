from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)


GuidelineStatus = Literal[
    "DRAFT",
    "ACTIVE",
    "RETIRED",
]


class GuidelineCreate(BaseModel):
    """Validate new guideline references."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    guideline_code: str = Field(
        min_length=2,
        max_length=100,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    title: str = Field(
        min_length=3,
        max_length=300,
    )

    category: str = Field(
        min_length=2,
        max_length=100,
    )

    version: str = Field(
        min_length=1,
        max_length=100,
    )

    organization: str = Field(
        min_length=2,
        max_length=250,
    )

    summary: str = Field(
        min_length=10,
        max_length=10000,
    )

    applicability: str = Field(
        min_length=5,
        max_length=5000,
    )

    limitations: str | None = Field(
        default=None,
        max_length=5000,
    )

    source_url: HttpUrl

    publication_date: date | None = None

    @field_validator("guideline_code")
    @classmethod
    def normalize_code(cls, value: str) -> str:

        return value.upper()

    @field_validator("source_url")
    @classmethod
    def validate_source(cls, value: HttpUrl):

        if value.scheme != "https":
            raise ValueError(
                "Guideline sources must use HTTPS."
            )

        if value.username or value.password:
            raise ValueError(
                "Source URLs cannot contain credentials."
            )

        return value

    @field_validator("publication_date")
    @classmethod
    def validate_publication_date(
        cls,
        value: date | None,
    ):

        if value is not None and value > date.today():
            raise ValueError(
                "Publication date cannot be in the future."
            )

        return value


class GuidelineActivation(BaseModel):
    """Record review dates for guideline activation."""

    model_config = ConfigDict(
        extra="forbid"
    )

    last_reviewed: date

    next_review_date: date

    @model_validator(mode="after")
    def validate_review_dates(self):

        if self.last_reviewed > date.today():
            raise ValueError(
                "Last review cannot be in the future."
            )

        if self.next_review_date <= date.today():
            raise ValueError(
                "Next review must be in the future."
            )

        if self.next_review_date <= self.last_reviewed:
            raise ValueError(
                "Next review must follow the last review."
            )

        return self


class GuidelineResponse(BaseModel):
    """Complete guideline information."""

    model_config = ConfigDict(
        from_attributes=True
    )

    id: UUID

    guideline_code: str

    title: str

    category: str

    version: str

    organization: str

    summary: str

    applicability: str

    limitations: str | None

    source_url: str

    publication_date: date | None

    last_reviewed: date | None

    next_review_date: date | None

    status: GuidelineStatus

    is_active: bool

    is_retired: bool

    is_review_due: bool

    is_current: bool

    created_at: datetime

    updated_at: datetime


class GuidelineListResponse(BaseModel):
    """Paginated guideline reference records."""

    total: int

    page: int

    limit: int

    total_pages: int

    has_next: bool

    has_previous: bool

    guidelines: list[GuidelineResponse]


class GuidelineCategoryResponse(BaseModel):
    """Available guideline categories."""

    total: int

    categories: list[str]