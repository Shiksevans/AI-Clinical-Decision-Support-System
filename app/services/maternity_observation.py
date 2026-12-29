
"""Transactional simulation-only maternity observation recording.

The public recording function owns a fresh SQLAlchemy session
transaction. All writes succeed together or roll back together.

Request UUIDs are reused as panel UUIDs for idempotent retries.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

import sqlalchemy as sa

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import MaternityPanel, MaternityReading

from app.schemas.maternity_observation import (
    MaternityPanelInput,
)

from app.services.maternity_recording_eligibility import (
    MaternityRecordingContext,
    validate_recording,
)


PANELS = MaternityPanel.__table__
READINGS = MaternityReading.__table__


@dataclass(frozen=True, slots=True)
class MaternityRecordingReceipt:

    panel_id: UUID
    patient_id: UUID
    pregnancy_id: UUID
    fetus_id: UUID | None
    subject_type: str
    observed_at: datetime
    reading_count: int
    simulation_only: bool
    created: bool


class MaternityObservationError(ValueError):

    def __init__(
        self,
        reason: str,
        message: str,
        status_code: int = 409,
    ):
        self.reason = reason
        self.status_code = status_code
        super().__init__(message)

    def detail(self):
        return {
            "reason": self.reason,
            "message": str(self),
        }


def conflict():
    raise MaternityObservationError(
        "REQUEST_ID_CONFLICT",
        "This request identifier conflicts with a saved submission.",
    )


def utc_time(value: datetime, sqlite: bool = False):

    if value.tzinfo is None:

        if not sqlite:
            raise MaternityObservationError(
                "INVALID_STORED_TIME",
                "Stored observation time is missing its timezone.",
            )

        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


def receipt(
    context: MaternityRecordingContext,
    request_id: UUID,
    created: bool,
):

    return MaternityRecordingReceipt(
        panel_id=request_id,
        patient_id=context.patient_id,
        pregnancy_id=context.pregnancy_id,
        fetus_id=context.fetus_id,
        subject_type=context.subject_type,
        observed_at=context.observed_at,
        reading_count=len(context.measurements),
        simulation_only=True,
        created=created,
    )


def expected_readings(context: MaternityRecordingContext):

    result = {}

    for item in context.measurements:

        definition = item.definition
        reading = item.reading

        result[definition.code] = {
            "code": definition.code,
            "revision": definition.revision,
            "kind": definition.kind,
            "unit": definition.unit,
            "number_value": reading.number_value,
            "text_value": reading.text_value,
            "missing_reason": reading.missing_reason,
            "method": reading.method,
            "body_site": reading.body_site,
            "device": reading.device,
            "notes": reading.notes,
        }

    return result


def verify_existing(
    db: Session,
    existing,
    context: MaternityRecordingContext,
    panel: MaternityPanelInput,
    request_id: UUID,
):

    if (
        existing["patient_id"] != context.patient_id
        or existing["pregnancy_id"] != context.pregnancy_id
        or existing["fetus_id"] != context.fetus_id
        or existing["subject_type"] != context.subject_type
        or existing["simulation_only"] is not True
        or existing["recorded_by"] != panel.recorded_by
        or existing["setting"] != panel.setting
        or existing["notes"] != panel.notes
    ):
        conflict()

    sqlite = db.get_bind().dialect.name == "sqlite"

    stored_time = utc_time(
        existing["observed_at"],
        sqlite=sqlite,
    )

    if stored_time != context.observed_at:
        conflict()

    expected = expected_readings(context)

    saved = db.execute(
        sa.select(READINGS)
        .where(READINGS.c.panel_id == request_id)
        .order_by(READINGS.c.code)
        .with_for_update()
    ).mappings().all()

    if len(saved) != len(expected):
        conflict()

    for row in saved:

        wanted = expected.get(row["code"])

        if wanted is None:
            conflict()

        for key, value in wanted.items():
            if row[key] != value:
                conflict()

    return receipt(
        context,
        request_id,
        created=False,
    )


def record_maternity_observation(
    db: Session,
    *,
    patient_id: UUID,
    pregnancy_id: UUID,
    request_id: UUID,
    panel: MaternityPanelInput,
) -> MaternityRecordingReceipt:

    if not isinstance(request_id, UUID) or request_id.int == 0:
        raise MaternityObservationError(
            "INVALID_REQUEST_ID",
            "A non-zero request UUID is required.",
            422,
        )

    if db.in_transaction():
        raise MaternityObservationError(
            "SESSION_ALREADY_ACTIVE",
            "Recording requires a fresh database session.",
            409,
        )

    panel = MaternityPanelInput.model_validate(panel)

    if "observed_at" not in panel.model_fields_set:

        raise MaternityObservationError(
            "OBSERVATION_TIME_REQUIRED",
            "An explicit observation timestamp is required "
            "for reliable submission retries.",
            422,
        )

    try:

        with db.begin():

            context = validate_recording(
                db,
                patient_id,
                pregnancy_id,
                panel,
            )

            existing = db.execute(
                sa.select(PANELS)
                .where(PANELS.c.id == request_id)
                .with_for_update()
            ).mappings().one_or_none()

            if existing is not None:

                result = verify_existing(
                    db,
                    existing,
                    context,
                    panel,
                    request_id,
                )

            else:

                db.execute(
                    PANELS.insert().values(
                        id=request_id,
                        patient_id=context.patient_id,
                        pregnancy_id=context.pregnancy_id,
                        fetus_id=context.fetus_id,
                        subject_type=context.subject_type,
                        observed_at=context.observed_at,
                        recorded_by=panel.recorded_by,
                        setting=panel.setting,
                        notes=panel.notes,
                        simulation_only=True,
                    )
                )

                expected = expected_readings(context)

                values = [
                    {
                        "id": uuid4(),
                        "panel_id": request_id,
                        **item,
                    }
                    for item in expected.values()
                ]

                db.execute(
                    READINGS.insert(),
                    values,
                )

                stored = db.scalar(
                    sa.select(sa.func.count())
                    .select_from(READINGS)
                    .where(
                        READINGS.c.panel_id == request_id
                    )
                )

                if stored != len(values):

                    raise MaternityObservationError(
                        "INCOMPLETE_RECORDING",
                        "The complete observation panel "
                        "could not be verified.",
                    )

                result = receipt(
                    context,
                    request_id,
                    created=True,
                )

        return result

    except IntegrityError as error:

        raise MaternityObservationError(
            "DATABASE_CONFLICT",
            "The database rejected the maternity observation. "
            "No partial panel was saved.",
        ) from error
