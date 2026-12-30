"""Simulation-only postpartum documentation eligibility.

No diagnosis, clinical scoring or treatment decisions.
The caller owns the database transaction.
"""

from datetime import datetime, timezone

from sqlalchemy import select

from app.models.delivery import DeliveryEpisode

from app.services.maternity_recording_eligibility import (
    reject,
)

POSTPARTUM_CODES = frozenset({
    "maternal_pulse",
    "vaginal_bleeding",
    "lochia",
    "uterine_tone",
})


def aware_utc(value):
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        reject(
            "TIMEZONE_REQUIRED",
            "A timezone-aware timestamp is required.",
        )

    return value.astimezone(timezone.utc)


def validate_postpartum_boundary(
    *,
    delivery,
    patient_id,
    pregnancy_id,
    observed_at,
    subject_type,
    fetus_id,
    measurement_codes,
    simulation_only,
    now=None,
):
    """Validate the postpartum documentation boundary."""

    if simulation_only is not True:
        reject(
            "SIMULATION_REQUIRED",
            "Only simulation documentation is supported.",
        )

    if subject_type != "maternal" or fetus_id is not None:
        reject(
            "POSTPARTUM_MATERNAL_ONLY",
            "Postpartum observations require a maternal subject.",
        )

    if (
        delivery is None
        or delivery["patient_id"] != patient_id
        or delivery["pregnancy_id"] != pregnancy_id
    ):
        reject(
            "DELIVERY_NOT_FOUND",
            "Delivery not found for this patient and pregnancy.",
            404,
        )

    if delivery["simulation_only"] is not True:
        reject(
            "DELIVERY_NOT_SIMULATION",
            "Only simulation deliveries are supported.",
            409,
        )

    if (
        delivery["status"] != "completed"
        or delivery["completed_at"] is None
    ):
        reject(
            "DELIVERY_NOT_COMPLETED",
            "A completed delivery is required.",
            409,
        )

    observed = aware_utc(observed_at)
    completed = aware_utc(delivery["completed_at"])
    current = aware_utc(
        now if now is not None
        else datetime.now(timezone.utc)
    )

    if observed < completed:
        reject(
            "BEFORE_DELIVERY_COMPLETION",
            "Observation precedes delivery completion.",
        )

    if observed > current:
        reject(
            "FUTURE_OBSERVATION",
            "Observation cannot be in the future.",
        )

    codes = tuple(measurement_codes)

    if not codes:
        reject(
            "POSTPARTUM_MEASUREMENT_REQUIRED",
            "At least one measurement is required.",
        )

    if any(code not in POSTPARTUM_CODES for code in codes):
        reject(
            "UNSUPPORTED_POSTPARTUM_MEASUREMENT",
            "Measurement is not enabled for postpartum recording.",
        )

    if len(set(codes)) != len(codes):
        reject(
            "DUPLICATE_POSTPARTUM_MEASUREMENT",
            "Duplicate measurements are not permitted.",
        )

    return observed


def lock_postpartum_delivery(
    db,
    *,
    patient_id,
    pregnancy_id,
    delivery_id,
):
    """Retrieve the exact delivery within the caller transaction.

    The caller must lock and validate the patient and pregnancy
    before calling this function.
    """

    if not db.in_transaction():
        reject(
            "TRANSACTION_REQUIRED",
            "An active transaction is required.",
            409,
        )

    table = DeliveryEpisode.__table__

    return db.execute(
        select(table)
        .where(
            table.c.id == delivery_id,
            table.c.patient_id == patient_id,
            table.c.pregnancy_id == pregnancy_id,
        )
        .with_for_update()
    ).mappings().one_or_none()