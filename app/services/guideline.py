from datetime import date
from math import ceil
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import ClinicalGuideline

from app.schemas.guideline import (
    GuidelineCreate,
    GuidelineActivation,
)


class GuidelineNotFoundError(Exception):
    """Guideline does not exist."""


class GuidelineConflictError(Exception):
    """Guideline version or status conflict."""


class GuidelineValidationError(Exception):
    """Guideline review data is invalid."""


def create_guideline(
    db: Session,
    data: GuidelineCreate,
) -> ClinicalGuideline:
    """Create a new draft guideline."""

    values = data.model_dump()

    values["source_url"] = str(data.source_url)

    guideline = ClinicalGuideline(
        **values,
        status="DRAFT",
    )

    try:

        db.add(guideline)
        db.commit()
        db.refresh(guideline)

        return guideline

    except IntegrityError as error:

        db.rollback()

        if getattr(error.orig, "sqlstate", None) == "23505":

            raise GuidelineConflictError(
                "This guideline version already exists."
            ) from error

        raise


def get_guideline(
    db: Session,
    guideline_id: UUID,
    lock: bool = False,
) -> ClinicalGuideline:
    """Retrieve a guideline by UUID."""

    statement = select(ClinicalGuideline).where(
        ClinicalGuideline.id == guideline_id
    )

    if lock:

        statement = (
            statement
            .with_for_update()
            .execution_options(populate_existing=True)
        )

    guideline = db.scalar(statement)

    if guideline is None:

        raise GuidelineNotFoundError(
            "Clinical guideline not found."
        )

    return guideline


def list_guidelines(
    db: Session,
    page: int = 1,
    limit: int = 10,
    category: str | None = None,
    status: str | None = None,
    search: str | None = None,
    review_due: bool = False,
) -> dict:
    """Search, filter and paginate guideline records."""

    conditions = []

    if category:

        conditions.append(
            func.lower(ClinicalGuideline.category)
            == category.strip().lower()
        )

    if status:

        conditions.append(
            ClinicalGuideline.status == status
        )

    if search:

        term = search.strip()

        conditions.append(
            or_(
                ClinicalGuideline.title.icontains(
                    term,
                    autoescape=True,
                ),

                ClinicalGuideline.guideline_code.icontains(
                    term,
                    autoescape=True,
                ),

                ClinicalGuideline.organization.icontains(
                    term,
                    autoescape=True,
                ),

                ClinicalGuideline.summary.icontains(
                    term,
                    autoescape=True,
                ),

                ClinicalGuideline.applicability.icontains(
                    term,
                    autoescape=True,
                ),
            )
        )

    if review_due:

        conditions.append(
            ClinicalGuideline.status == "ACTIVE"
        )

        conditions.append(
            ClinicalGuideline.next_review_date
            <= date.today()
        )

    count_statement = (
        select(func.count())
        .select_from(ClinicalGuideline)
        .where(*conditions)
    )

    total = db.scalar(count_statement) or 0

    total_pages = ceil(total / limit)

    offset = (page - 1) * limit

    statement = (
        select(ClinicalGuideline)
        .where(*conditions)
        .order_by(
            ClinicalGuideline.title.asc(),
            ClinicalGuideline.created_at.desc(),
            ClinicalGuideline.id.asc(),
        )
        .offset(offset)
        .limit(limit)
    )

    guidelines = db.scalars(statement).all()

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_previous": page > 1 and total > 0,
        "guidelines": guidelines,
    }


def get_guideline_categories(db: Session) -> dict:
    """Retrieve distinct guideline categories."""

    statement = (
        select(ClinicalGuideline.category)
        .distinct()
        .order_by(
            ClinicalGuideline.category.asc()
        )
    )

    categories = list(
        db.scalars(statement).all()
    )

    return {
        "total": len(categories),
        "categories": categories,
    }


def activate_guideline(
    db: Session,
    guideline_id: UUID,
    review: GuidelineActivation,
) -> ClinicalGuideline:
    """Activate a reviewed draft guideline."""

    try:

        guideline = get_guideline(
            db,
            guideline_id,
            lock=True,
        )

        if guideline.status == "ACTIVE":

            raise GuidelineConflictError(
                "Guideline is already active."
            )

        if guideline.status == "RETIRED":

            raise GuidelineConflictError(
                "Create a new version instead of "
                "reactivating a retired guideline."
            )

        if (
            guideline.publication_date is not None
            and review.last_reviewed
            < guideline.publication_date
        ):

            raise GuidelineValidationError(
                "Review date cannot precede publication."
            )

        existing = db.scalar(
            select(ClinicalGuideline).where(
                ClinicalGuideline.guideline_code
                == guideline.guideline_code,

                ClinicalGuideline.status == "ACTIVE",

                ClinicalGuideline.id != guideline.id,
            )
        )

        if existing is not None:

            raise GuidelineConflictError(
                "An active version already exists. "
                "Retire it before activating another."
            )

        guideline.status = "ACTIVE"

        guideline.last_reviewed = review.last_reviewed

        guideline.next_review_date = (
            review.next_review_date
        )

        db.commit()
        db.refresh(guideline)

        return guideline

    except IntegrityError as error:

        db.rollback()

        if getattr(error.orig, "sqlstate", None) == "23505":

            raise GuidelineConflictError(
                "Another active version already exists."
            ) from error

        raise

    except Exception:

        db.rollback()
        raise


def retire_guideline(
    db: Session,
    guideline_id: UUID,
) -> ClinicalGuideline:
    """Retire a guideline while preserving its history."""

    try:

        guideline = get_guideline(
            db,
            guideline_id,
            lock=True,
        )

        if guideline.status == "RETIRED":

            raise GuidelineConflictError(
                "Guideline is already retired."
            )

        guideline.status = "RETIRED"

        db.commit()
        db.refresh(guideline)

        return guideline

    except Exception:

        db.rollback()
        raise