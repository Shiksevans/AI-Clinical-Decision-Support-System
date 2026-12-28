from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.guideline import (
    GuidelineCreate,
    GuidelineActivation,
    GuidelineResponse,
    GuidelineListResponse,
    GuidelineCategoryResponse,
    GuidelineStatus,
)

from app.services.guideline import (
    GuidelineNotFoundError,
    GuidelineConflictError,
    GuidelineValidationError,
    create_guideline,
    get_guideline,
    list_guidelines,
    get_guideline_categories,
    activate_guideline,
    retire_guideline,
)


router = APIRouter(
    prefix="/guidelines",
    tags=["Clinical Guidelines Library"],
)


@router.post(
    "/",
    response_model=GuidelineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft clinical guideline",
)
def register_guideline(
    data: GuidelineCreate,
    db: Session = Depends(get_db),
):

    try:

        return create_guideline(db, data)

    except GuidelineConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.get(
    "/",
    response_model=GuidelineListResponse,
    summary="Retrieve clinical guidelines",
)
def retrieve_guidelines(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    category: str | None = None,
    status: GuidelineStatus | None = None,
    db: Session = Depends(get_db),
):

    return list_guidelines(
        db=db,
        page=page,
        limit=limit,
        category=category,
        status=status,
    )


@router.get(
    "/search",
    response_model=GuidelineListResponse,
    summary="Search clinical guidelines",
)
def search_guidelines(
    q: str = Query(
        ...,
        min_length=1,
        max_length=200,
    ),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    category: str | None = None,
    status: GuidelineStatus | None = None,
    db: Session = Depends(get_db),
):

    if not q.strip():

        raise HTTPException(
            status_code=422,
            detail="Search term cannot be empty.",
        )

    return list_guidelines(
        db=db,
        page=page,
        limit=limit,
        category=category,
        status=status,
        search=q,
    )


@router.get(
    "/categories",
    response_model=GuidelineCategoryResponse,
    summary="Retrieve guideline categories",
)
def guideline_categories(
    db: Session = Depends(get_db),
):

    return get_guideline_categories(db)


@router.get(
    "/review-due",
    response_model=GuidelineListResponse,
    summary="Retrieve active guidelines due for review",
)
def guidelines_due_for_review(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):

    return list_guidelines(
        db=db,
        page=page,
        limit=limit,
        review_due=True,
    )


@router.get(
    "/{guideline_id}",
    response_model=GuidelineResponse,
    summary="Retrieve an individual guideline",
)
def retrieve_guideline(
    guideline_id: UUID,
    db: Session = Depends(get_db),
):

    try:

        return get_guideline(db, guideline_id)

    except GuidelineNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@router.patch(
    "/{guideline_id}/activate",
    response_model=GuidelineResponse,
    summary="Activate a reviewed guideline",
)
def activate_guideline_record(
    guideline_id: UUID,
    review: GuidelineActivation,
    db: Session = Depends(get_db),
):

    try:

        return activate_guideline(
            db,
            guideline_id,
            review,
        )

    except GuidelineNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except GuidelineConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    except GuidelineValidationError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@router.patch(
    "/{guideline_id}/retire",
    response_model=GuidelineResponse,
    summary="Retire a clinical guideline",
)
def retire_guideline_record(
    guideline_id: UUID,
    db: Session = Depends(get_db),
):

    try:

        return retire_guideline(
            db,
            guideline_id,
        )

    except GuidelineNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except GuidelineConflictError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error