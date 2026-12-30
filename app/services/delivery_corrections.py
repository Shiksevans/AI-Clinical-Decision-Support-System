"""Transactional correction service for simulated delivery records."""

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.engine import Connection

from app.models.delivery import (
    BirthOutcome,
    DeliveryEpisode,
    NewbornLink,
)


class DeliveryCorrectionError(ValueError):
    """A requested correction cannot be performed."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class DeliveryCorrectionReceipt:
    scope: str
    patient_id: UUID
    pregnancy_id: UUID
    delivery_id: UUID
    outcome_ids: tuple[UUID, ...]
    link_ids: tuple[UUID, ...]
    delivery_invalidated: bool
    corrected_at: datetime
    corrected_by: str
    reason: str


def reject(code: str, message: str):
    raise DeliveryCorrectionError(code, message)


def required_text(value, name, maximum):

    if not isinstance(value, str):
        reject("invalid_" + name, name + " must be text.")

    value = value.strip()

    if not value:
        reject("invalid_" + name, name + " is required.")

    if len(value) > maximum:
        reject("invalid_" + name, name + " is too long.")

    if "\x00" in value:
        reject("invalid_" + name, name + " contains invalid characters.")

    return value


def require_uuid(value, name):

    if not isinstance(value, UUID):
        reject("invalid_" + name, name + " must be a UUID.")

    return value


def correct_delivery_records(
    connection: Connection,
    *,
    patient_id: UUID,
    pregnancy_id: UUID,
    delivery_id: UUID,
    scope: str,
    corrected_by: str,
    reason: str,
    outcome_id: UUID | None = None,
    link_id: UUID | None = None,
) -> DeliveryCorrectionReceipt:
    """
    Invalidate related records inside an existing transaction.

    The caller owns the outer transaction and authorization.
    This function never commits independently.
    """

    if connection.dialect.name != "postgresql":
        reject(
            "unsupported_database",
            "PostgreSQL is required for delivery correction.",
        )

    if not connection.in_transaction():
        reject(
            "transaction_required",
            "An active transaction is required.",
        )

    require_uuid(patient_id, "patient_id")
    require_uuid(pregnancy_id, "pregnancy_id")
    require_uuid(delivery_id, "delivery_id")

    corrected_by = required_text(
        corrected_by,
        "corrected_by",
        120,
    )

    reason = required_text(
        reason,
        "reason",
        4000,
    )

    if scope not in ("delivery", "outcome", "link"):
        reject("invalid_scope", "Unsupported correction scope.")

    if scope == "delivery":

        if outcome_id is not None or link_id is not None:
            reject(
                "invalid_target",
                "Delivery correction cannot specify child targets.",
            )

    elif scope == "outcome":

        require_uuid(outcome_id, "outcome_id")

        if link_id is not None:
            reject(
                "invalid_target",
                "Outcome correction cannot specify a link target.",
            )

    else:

        require_uuid(outcome_id, "outcome_id")
        require_uuid(link_id, "link_id")

    delivery = DeliveryEpisode.__table__
    outcome = BirthOutcome.__table__
    link = NewbornLink.__table__

    with connection.begin_nested():

        parent = connection.execute(
            sa.select(delivery)
            .where(
                delivery.c.id == delivery_id,
                delivery.c.patient_id == patient_id,
                delivery.c.pregnancy_id == pregnancy_id,
                delivery.c.simulation_only.is_(True),
            )
            .with_for_update()
        ).mappings().one_or_none()

        if parent is None:
            reject(
                "delivery_not_found",
                "Matching simulated delivery was not found.",
            )

        if parent["status"] == "entered_in_error":
            reject(
                "delivery_already_invalidated",
                "Delivery has already been invalidated.",
            )

        outcome_query = sa.select(outcome).where(
            outcome.c.delivery_id == delivery_id,
            outcome.c.patient_id == patient_id,
            outcome.c.pregnancy_id == pregnancy_id,
            outcome.c.simulation_only.is_(True),
            outcome.c.record_status == "current",
        )

        if scope != "delivery":
            outcome_query = outcome_query.where(
                outcome.c.id == outcome_id
            )

        outcomes = connection.execute(
            outcome_query
            .order_by(outcome.c.id)
            .with_for_update()
        ).mappings().all()

        if scope != "delivery" and len(outcomes) != 1:
            reject(
                "outcome_not_current",
                "A matching current birth outcome is required.",
            )

        selected_outcomes = tuple(
            row["id"] for row in outcomes
        )

        links = []

        if selected_outcomes:

            link_query = sa.select(link).where(
                link.c.birth_outcome_id.in_(selected_outcomes),
                link.c.maternal_patient_id == patient_id,
                link.c.simulation_only.is_(True),
                link.c.record_status == "current",
            )

            if scope == "link":
                link_query = link_query.where(
                    link.c.id == link_id
                )

            links = connection.execute(
                link_query
                .order_by(link.c.id)
                .with_for_update()
            ).mappings().all()

        if scope == "link" and len(links) != 1:
            reject(
                "link_not_current",
                "A matching current newborn link is required.",
            )

        selected_links = tuple(
            row["id"] for row in links
        )

        corrected_at = datetime.now(timezone.utc)

        metadata = {
            "entered_in_error_at": corrected_at,
            "entered_in_error_by": corrected_by,
            "entered_in_error_reason": reason,
        }

        if selected_links:

            result = connection.execute(
                link.update()
                .where(
                    link.c.id.in_(selected_links),
                    link.c.record_status == "current",
                    link.c.maternal_patient_id == patient_id,
                )
                .values(
                    record_status="entered_in_error",
                    **metadata,
                )
            )

            if result.rowcount != len(selected_links):
                reject(
                    "link_conflict",
                    "Newborn linkage changed during correction.",
                )

        invalidated_outcomes = ()

        if scope in ("outcome", "delivery") and selected_outcomes:

            result = connection.execute(
                outcome.update()
                .where(
                    outcome.c.id.in_(selected_outcomes),
                    outcome.c.delivery_id == delivery_id,
                    outcome.c.record_status == "current",
                )
                .values(
                    record_status="entered_in_error",
                    **metadata,
                )
            )

            if result.rowcount != len(selected_outcomes):
                reject(
                    "outcome_conflict",
                    "Birth outcome changed during correction.",
                )

            invalidated_outcomes = selected_outcomes

        if scope == "delivery":

            result = connection.execute(
                delivery.update()
                .where(
                    delivery.c.id == delivery_id,
                    delivery.c.patient_id == patient_id,
                    delivery.c.pregnancy_id == pregnancy_id,
                    delivery.c.status != "entered_in_error",
                )
                .values(
                    status="entered_in_error",
                    **metadata,
                )
            )

            if result.rowcount != 1:
                reject(
                    "delivery_conflict",
                    "Delivery changed during correction.",
                )

        return DeliveryCorrectionReceipt(
            scope=scope,
            patient_id=patient_id,
            pregnancy_id=pregnancy_id,
            delivery_id=delivery_id,
            outcome_ids=invalidated_outcomes,
            link_ids=selected_links,
            delivery_invalidated=scope == "delivery",
            corrected_at=corrected_at,
            corrected_by=corrected_by,
            reason=reason,
        )