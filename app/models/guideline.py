import uuid

from datetime import date, datetime

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ClinicalGuideline(Base):
    """
    Versioned clinical guideline reference.

    Stores reference metadata and original summaries
    for the WardLight AI educational application.
    """

    __tablename__ = "clinical_guidelines"

    __table_args__ = (

        CheckConstraint(
            "length(trim(guideline_code)) > 0",
            name="ck_guideline_code",
        ),

        CheckConstraint(
            "length(trim(title)) > 0",
            name="ck_guideline_title",
        ),

        CheckConstraint(
            "length(trim(category)) > 0",
            name="ck_guideline_category",
        ),

        CheckConstraint(
            "length(trim(version)) > 0",
            name="ck_guideline_version",
        ),

        CheckConstraint(
            "length(trim(organization)) > 0",
            name="ck_guideline_organization",
        ),

        CheckConstraint(
            "length(trim(summary)) > 0",
            name="ck_guideline_summary",
        ),

        CheckConstraint(
            "length(trim(applicability)) > 0",
            name="ck_guideline_applicability",
        ),

        CheckConstraint(
            "length(trim(source_url)) > 0",
            name="ck_guideline_source_url",
        ),

        CheckConstraint(
            "source_url LIKE 'https://%'",
            name="ck_guideline_https_source",
        ),

        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'RETIRED')",
            name="ck_guideline_status",
        ),

        CheckConstraint(
            """
            last_reviewed IS NULL
            OR publication_date IS NULL
            OR last_reviewed >= publication_date
            """,
            name="ck_guideline_review_after_publication",
        ),

        CheckConstraint(
            """
            next_review_date IS NULL
            OR last_reviewed IS NULL
            OR next_review_date > last_reviewed
            """,
            name="ck_guideline_next_review",
        ),

        CheckConstraint(
            """
            status != 'ACTIVE'
            OR (
                last_reviewed IS NOT NULL
                AND next_review_date IS NOT NULL
            )
            """,
            name="ck_guideline_active_review",
        ),

        UniqueConstraint(
            "guideline_code",
            "version",
            name="uq_guideline_code_version",
        ),

        Index(
            "ix_guideline_category_status",
            "category",
            "status",
        ),

        Index(
            "ix_guideline_title",
            "title",
        ),

        Index(
            "ix_guideline_organization",
            "organization",
        ),

        Index(
            "ix_guideline_next_review",
            "next_review_date",
        ),

        # Only one active version per guideline.
        Index(
            "uq_guideline_active_version",
            "guideline_code",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    guideline_code: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    title: Mapped[str] = mapped_column(
        String(300),
        nullable=False,
    )

    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    version: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    organization: Mapped[str] = mapped_column(
        String(250),
        nullable=False,
    )

    summary: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    applicability: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    limitations: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    source_url: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    publication_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    last_reviewed: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    next_review_date: Mapped[date | None] = mapped_column(
        Date,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
        server_default="DRAFT",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    @property
    def is_active(self) -> bool:
        """Check whether this guideline is active."""

        return self.status == "ACTIVE"

    @property
    def is_retired(self) -> bool:
        """Check whether this version is retired."""

        return self.status == "RETIRED"

    @property
    def is_review_due(self) -> bool:
        """Check whether verification is due."""

        if self.next_review_date is None:
            return True

        return self.next_review_date <= date.today()

    @property
    def is_current(self) -> bool:
        """Check active status and internal review date."""

        return self.is_active and not self.is_review_due

    def __repr__(self) -> str:

        return (
            f"<ClinicalGuideline "
            f"code={self.guideline_code} "
            f"version={self.version} "
            f"status={self.status}>"
        )