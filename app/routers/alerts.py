from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.alert import (
    AlertResponse,
    AlertListResponse,
    AlertAcknowledgement,
    AlertSummaryResponse,
    AlertSeverity,
    AlertStatus,
)

from app.services.alert_management import (
    AlertNotFoundError,
    AlertAlreadyAcknowledgedError,
    AlertPatientNotFoundError,
    get_alert_by_id,
    get_alerts,
    acknowledge_alert,
    get_alert_summary,
)


router = APIRouter(
    tags=["Clinical Alert Management"],
)


@router.get(
    "/alerts/",
    response_model=AlertListResponse,
    summary="Retrieve all clinical alerts",
)
def list_alerts(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    severity: AlertSeverity | None = None,
    status: AlertStatus | None = None,
    db: Session = Depends(get_db),
):

    return get_alerts(
        db=db,
        page=page,
        limit=limit,
        severity=severity,
        status=status,
    )


@router.get(
    "/alerts/open",
    response_model=AlertListResponse,
    summary="Retrieve unacknowledged alerts",
)
def list_open_alerts(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    severity: AlertSeverity | None = None,
    db: Session = Depends(get_db),
):

    return get_alerts(
        db=db,
        page=page,
        limit=limit,
        severity=severity,
        status="OPEN",
    )


@router.get(
    "/alerts/summary",
    response_model=AlertSummaryResponse,
    summary="Retrieve dashboard alert statistics",
)
def alert_statistics(
    db: Session = Depends(get_db),
):

    return get_alert_summary(db)


@router.get(
    "/alerts/{alert_id}",
    response_model=AlertResponse,
    summary="Retrieve individual clinical alert",
)
def retrieve_alert(
    alert_id: UUID,
    db: Session = Depends(get_db),
):

    try:

        return get_alert_by_id(
            db=db,
            alert_id=alert_id,
        )

    except AlertNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@router.get(
    "/patients/{patient_id}/alerts",
    response_model=AlertListResponse,
    summary="Retrieve patient-specific alerts",
)
def patient_alerts(
    patient_id: UUID,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=100),
    severity: AlertSeverity | None = None,
    status: AlertStatus | None = None,
    db: Session = Depends(get_db),
):

    try:

        return get_alerts(
            db=db,
            patient_id=patient_id,
            page=page,
            limit=limit,
            severity=severity,
            status=status,
        )

    except AlertPatientNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error


@router.patch(
    "/alerts/{alert_id}/acknowledge",
    response_model=AlertResponse,
    summary="Acknowledge a clinical alert",
)
def acknowledge_clinical_alert(
    alert_id: UUID,
    acknowledgement: AlertAcknowledgement,
    db: Session = Depends(get_db),
):

    try:

        return acknowledge_alert(
            db=db,
            alert_id=alert_id,
            acknowledged_by=(
                acknowledgement.acknowledged_by
            ),
        )

    except AlertNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error),
        ) from error

    except AlertAlreadyAcknowledgedError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error