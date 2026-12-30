"""Simulation-only transactional postpartum observations."""

from uuid import UUID, uuid4

import sqlalchemy as sa

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.delivery import DeliveryEpisode
from app.models.postpartum import PostpartumLink

from app.schemas.maternity_observation import MaternityPanelInput

from app.services.maternity_observation import (
    PANELS,
    READINGS,
    MaternityObservationError,
    expected_readings,
    receipt,
    verify_existing,
)

from app.services.maternity_recording_eligibility import (
    validate_recording,
    reject,
)

from app.services.postpartum_eligibility import (
    lock_postpartum_delivery,
    validate_postpartum_boundary,
)


LINKS = PostpartumLink.__table__
DELIVERIES = DeliveryEpisode.__table__


def require_identity(value, label):

    if not isinstance(value, UUID) or value.int == 0:
        reject(
            "INVALID_IDENTITY",
            f"A non-zero {label} UUID is required.",
        )


def record_postpartum(
    db: Session,
    *,
    patient_id: UUID,
    pregnancy_id: UUID,
    delivery_id: UUID,
    request_id: UUID,
    panel: MaternityPanelInput,
):
    """Save the panel, readings and delivery link atomically."""

    for value, label in (
        (patient_id, "patient"),
        (pregnancy_id, "pregnancy"),
        (delivery_id, "delivery"),
        (request_id, "request"),
    ):
        require_identity(value, label)

    if db.in_transaction():
        reject(
            "SESSION_ALREADY_ACTIVE",
            "A fresh recording session is required.",
            409,
        )

    if db.get_bind().dialect.name != "postgresql":
        reject(
            "POSTGRESQL_REQUIRED",
            "Postpartum recording requires PostgreSQL.",
            409,
        )

    panel = MaternityPanelInput.model_validate(panel)

    if "observed_at" not in panel.model_fields_set:
        reject(
            "OBSERVATION_TIME_REQUIRED",
            "An explicit observation time is required.",
        )

    if panel.subject_type != "maternal" or panel.fetus_id is not None:
        reject(
            "POSTPARTUM_MATERNAL_ONLY",
            "Postpartum observations require a maternal subject.",
        )

    try:

        with db.begin():

            context = validate_recording(
                db,
                patient_id,
                pregnancy_id,
                panel,
            )

            delivery = lock_postpartum_delivery(
                db,
                patient_id=patient_id,
                pregnancy_id=pregnancy_id,
                delivery_id=delivery_id,
            )

            validate_postpartum_boundary(
                delivery=delivery,
                patient_id=patient_id,
                pregnancy_id=pregnancy_id,
                observed_at=context.observed_at,
                subject_type=context.subject_type,
                fetus_id=context.fetus_id,
                measurement_codes=[
                    item.definition.code
                    for item in context.measurements
                ],
                simulation_only=panel.simulation_only,
            )

            existing_link = db.execute(
                sa.select(LINKS)
                .where(
                    LINKS.c.delivery_id == delivery_id,
                    LINKS.c.idempotency_key == request_id,
                )
                .with_for_update()
            ).mappings().one_or_none()

            existing_panel = db.execute(
                sa.select(PANELS)
                .where(PANELS.c.id == request_id)
                .with_for_update()
            ).mappings().one_or_none()

            if existing_link is not None:

                if (
                    existing_panel is None
                    or existing_link["panel_id"] != request_id
                    or existing_link["patient_id"] != patient_id
                    or existing_link["pregnancy_id"] != pregnancy_id
                ):
                    raise MaternityObservationError(
                        "REQUEST_ID_CONFLICT",
                        "The request conflicts with an existing record.",
                    )

                result = verify_existing(
                    db,
                    existing_panel,
                    context,
                    panel,
                    request_id,
                )

            else:

                if existing_panel is not None:
                    raise MaternityObservationError(
                        "REQUEST_ID_CONFLICT",
                        "The request belongs to another observation.",
                    )

                db.execute(
                    PANELS.insert().values(
                        id=request_id,
                        patient_id=patient_id,
                        pregnancy_id=pregnancy_id,
                        fetus_id=None,
                        subject_type="maternal",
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
                        **reading,
                    }
                    for reading in expected.values()
                ]

                db.execute(READINGS.insert(), values)

                saved_count = db.scalar(
                    sa.select(sa.func.count())
                    .select_from(READINGS)
                    .where(READINGS.c.panel_id == request_id)
                )

                if saved_count != len(values):
                    raise MaternityObservationError(
                        "INCOMPLETE_RECORDING",
                        "The observation panel is incomplete.",
                    )

                db.execute(
                    LINKS.insert().values(
                        id=uuid4(),
                        patient_id=patient_id,
                        pregnancy_id=pregnancy_id,
                        delivery_id=delivery_id,
                        panel_id=request_id,
                        subject_type="maternal",
                        idempotency_key=request_id,
                        simulation_only=True,
                    )
                )

                result = receipt(
                    context,
                    request_id,
                    created=True,
                )

        return result

    except IntegrityError as exc:

        raise MaternityObservationError(
            "POSTPARTUM_DATABASE_CONFLICT",
            "The database rejected the observation. "
            "The complete submission was rolled back.",
            409,
        ) from exc


def postpartum_history(
    db: Session,
    *,
    patient_id: UUID,
    pregnancy_id: UUID,
    delivery_id: UUID,
    page: int = 1,
    limit: int = 20,
    start_at=None,
    end_at=None,
):
    """Retrieve delivery-specific simulation observation history."""

    for value, label in (
        (patient_id, "patient"),
        (pregnancy_id, "pregnancy"),
        (delivery_id, "delivery"),
    ):
        require_identity(value, label)

    if page < 1 or limit < 1 or limit > 100:
        reject(
            "INVALID_PAGINATION",
            "Invalid history pagination.",
        )

    for value in (start_at, end_at):

        if value is not None and (
            value.tzinfo is None
            or value.utcoffset() is None
        ):
            reject(
                "TIMEZONE_REQUIRED",
                "History filters require timezone-aware timestamps.",
            )

    if (
        start_at is not None
        and end_at is not None
        and start_at > end_at
    ):
        reject(
            "INVALID_DATE_RANGE",
            "Start time cannot be later than end time.",
        )

    delivery = db.execute(
        sa.select(DELIVERIES)
        .where(
            DELIVERIES.c.id == delivery_id,
            DELIVERIES.c.patient_id == patient_id,
            DELIVERIES.c.pregnancy_id == pregnancy_id,
            DELIVERIES.c.simulation_only.is_(True),
        )
    ).mappings().one_or_none()

    if delivery is None:
        reject(
            "DELIVERY_NOT_FOUND",
            "Delivery not found for this patient and pregnancy.",
            404,
        )

    if (
        delivery["status"] not in ("completed", "entered_in_error")
        or delivery["completed_at"] is None
    ):
        reject(
            "DELIVERY_NOT_COMPLETED",
            "Postpartum history requires delivery completion.",
            409,
        )

    joined = LINKS.join(
        PANELS,
        sa.and_(
            LINKS.c.panel_id == PANELS.c.id,
            LINKS.c.patient_id == PANELS.c.patient_id,
            LINKS.c.pregnancy_id == PANELS.c.pregnancy_id,
        ),
    )

    conditions = [
        LINKS.c.delivery_id == delivery_id,
        LINKS.c.patient_id == patient_id,
        LINKS.c.pregnancy_id == pregnancy_id,
        LINKS.c.simulation_only.is_(True),
        LINKS.c.subject_type == "maternal",
        PANELS.c.subject_type == "maternal",
        PANELS.c.fetus_id.is_(None),
        PANELS.c.simulation_only.is_(True),
        PANELS.c.observed_at >= delivery["completed_at"],
    ]

    if start_at is not None:
        conditions.append(PANELS.c.observed_at >= start_at)

    if end_at is not None:
        conditions.append(PANELS.c.observed_at <= end_at)

    total = db.scalar(
        sa.select(sa.func.count())
        .select_from(joined)
        .where(*conditions)
    )

    rows = db.execute(
        sa.select(
            PANELS.c.id.label("panel_id"),
            PANELS.c.observed_at,
            PANELS.c.created_at,
            PANELS.c.recorded_by,
            PANELS.c.setting,
            PANELS.c.notes,
            LINKS.c.id.label("postpartum_link_id"),
        )
        .select_from(joined)
        .where(*conditions)
        .order_by(
            PANELS.c.observed_at.desc(),
            PANELS.c.id.desc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
    ).mappings().all()

    panel_ids = [row["panel_id"] for row in rows]

    grouped = {identity: [] for identity in panel_ids}

    if panel_ids:

        values = db.execute(
            sa.select(READINGS)
            .where(READINGS.c.panel_id.in_(panel_ids))
            .order_by(
                READINGS.c.panel_id,
                READINGS.c.code,
            )
        ).mappings().all()

        for value in values:
            grouped[value["panel_id"]].append(dict(value))

    return {
        "patient_id": patient_id,
        "pregnancy_id": pregnancy_id,
        "delivery_id": delivery_id,
        "delivery_status": delivery["status"],
        "completed_at": delivery["completed_at"],
        "historical_only": (
            delivery["status"] == "entered_in_error"
        ),
        "simulation_only": True,
        "page": page,
        "limit": limit,
        "total": total,
        "items": [
            {
                **dict(row),
                "readings": grouped[row["panel_id"]],
            }
            for row in rows
        ],
    }
