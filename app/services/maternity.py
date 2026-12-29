
"""Transactional maternity registration and historical retrieval."""

from fastapi import HTTPException

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.models import (
    Patient,
    PregnancyEpisode,
    PregnancyFetus,
)


def require_patient(db, patient_id, writing=False):

    statement = select(Patient).where(
        Patient.id == patient_id
    )

    if writing:

        statement = statement.with_for_update()

    patient = db.scalar(statement)

    if patient is None:

        raise HTTPException(
            404,
            "Patient not found.",
        )

    if writing and not patient.is_active:

        raise HTTPException(
            409,
            "Inactive patient cannot receive new records.",
        )

    return patient


def require_episode(
    db,
    patient_id,
    episode_id,
    writing=False,
):

    statement = select(PregnancyEpisode).where(
        PregnancyEpisode.id == episode_id,
        PregnancyEpisode.patient_id == patient_id,
    )

    if writing:

        statement = statement.with_for_update()

    episode = db.scalar(statement)

    if episode is None:

        raise HTTPException(
            404,
            "Pregnancy episode not found for this patient.",
        )

    return episode


def episode_fetuses(db, episode_id):

    return list(
        db.scalars(
            select(PregnancyFetus)
            .where(
                PregnancyFetus.pregnancy_id == episode_id
            )
            .order_by(
                PregnancyFetus.fetus_number,
                PregnancyFetus.id,
            )
        ).all()
    )


def serialize_episode(episode, fetuses):

    data = {
        column.name: getattr(episode, column.name)
        for column in episode.__table__.columns
    }

    registered = sum(
        fetus.status != "entered_in_error"
        for fetus in fetuses
    )

    documented = episode.fetal_count

    if documented is None:

        status = (
            "unknown"
            if registered == 0
            else "mismatch"
        )

    elif registered == 0:

        status = "pending"

    elif registered == documented:

        status = "complete"

    else:

        status = "mismatch"

    return {
        **data,
        "registered_fetal_count": registered,
        "identity_status": status,
        "fetuses": fetuses,
    }


def validate_patient_dates(patient, payload):

    for value in [
        payload.last_menstrual_period,
        payload.dating_reference_date,
        payload.pregnancy_end_date,
        payload.estimated_due_date,
    ]:

        if value and value < patient.date_of_birth:

            raise HTTPException(
                422,
                "Pregnancy date precedes patient birth.",
            )


def add_fetal_identities(
    db,
    episode,
    patient,
    items,
    recorded_by,
):

    if episode.status != "active":

        raise HTTPException(
            409,
            "Fetal registration requires an active episode.",
        )

    if not items:

        raise HTTPException(
            422,
            "At least one fetal identity is required.",
        )

    if episode_fetuses(db, episode.id):

        raise HTTPException(
            409,
            "Fetal identities have already been registered.",
        )

    if (
        episode.fetal_count is not None
        and episode.fetal_count != len(items)
    ):

        raise HTTPException(
            422,
            "Submitted identities must match the documented fetal count.",
        )

    if episode.fetal_count is None:

        episode.fetal_count = len(items)

    for item in items:

        identified = item.identified_on

        if identified and identified < patient.date_of_birth:

            raise HTTPException(
                422,
                "Identification precedes patient birth.",
            )

        if (
            identified
            and episode.last_menstrual_period
            and identified < episode.last_menstrual_period
        ):

            raise HTTPException(
                422,
                "Identification precedes LMP.",
            )

        fetus = PregnancyFetus(
            pregnancy_id=episode.id,
            recorded_by=recorded_by,
            simulation_only=True,
            status="active",
            **item.model_dump(),
        )

        db.add(fetus)

    db.flush()


def create_pregnancy(db, patient_id, payload):

    try:

        patient = require_patient(
            db,
            patient_id,
            writing=True,
        )

        validate_patient_dates(patient, payload)

        if payload.status == "active":

            active = db.scalar(
                select(PregnancyEpisode.id)
                .where(
                    PregnancyEpisode.patient_id == patient_id,
                    PregnancyEpisode.status == "active",
                )
            )

            if active is not None:

                raise HTTPException(
                    409,
                    "Patient already has an active pregnancy.",
                )

        episode = PregnancyEpisode(
            patient_id=patient_id,
            **payload.model_dump(
                exclude={"fetuses"}
            ),
        )

        db.add(episode)
        db.flush()

        if payload.fetuses:

            add_fetal_identities(
                db,
                episode,
                patient,
                payload.fetuses,
                payload.recorded_by,
            )

        from app.schemas.maternity import PregnancyResponse

        result = PregnancyResponse.model_validate(
            serialize_episode(
                episode,
                episode_fetuses(db, episode.id),
            )
        )

        db.commit()

        return result

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            409,
            "Pregnancy registration conflicts with existing records.",
        ) from error

    except Exception:

        db.rollback()
        raise


def register_fetuses(
    db,
    patient_id,
    episode_id,
    payload,
):

    try:

        patient = require_patient(
            db,
            patient_id,
            writing=True,
        )

        episode = require_episode(
            db,
            patient_id,
            episode_id,
            writing=True,
        )

        add_fetal_identities(
            db,
            episode,
            patient,
            payload.fetuses,
            payload.recorded_by,
        )

        from app.schemas.maternity import PregnancyResponse

        result = PregnancyResponse.model_validate(
            serialize_episode(
                episode,
                episode_fetuses(db, episode.id),
            )
        )

        db.commit()

        return result

    except IntegrityError as error:

        db.rollback()

        raise HTTPException(
            409,
            "Fetal registration conflicts with existing records.",
        ) from error

    except Exception:

        db.rollback()
        raise


def pregnancy_detail(db, patient_id, episode_id):

    require_patient(db, patient_id)

    episode = require_episode(
        db,
        patient_id,
        episode_id,
    )

    return serialize_episode(
        episode,
        episode_fetuses(db, episode.id),
    )


def active_pregnancy(db, patient_id):

    require_patient(db, patient_id)

    episode = db.scalar(
        select(PregnancyEpisode)
        .where(
            PregnancyEpisode.patient_id == patient_id,
            PregnancyEpisode.status == "active",
        )
    )

    if episode is None:

        raise HTTPException(
            404,
            "No active pregnancy recorded.",
        )

    return serialize_episode(
        episode,
        episode_fetuses(db, episode.id),
    )


def pregnancy_history(db, patient_id, page, limit):

    require_patient(db, patient_id)

    condition = (
        PregnancyEpisode.patient_id == patient_id
    )

    total = db.scalar(
        select(func.count())
        .select_from(PregnancyEpisode)
        .where(condition)
    ) or 0

    episodes = list(
        db.scalars(
            select(PregnancyEpisode)
            .where(condition)
            .order_by(
                PregnancyEpisode.created_at.desc(),
                PregnancyEpisode.id.desc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        ).all()
    )

    grouped = {
        episode.id: []
        for episode in episodes
    }

    if grouped:

        fetuses = db.scalars(
            select(PregnancyFetus)
            .where(
                PregnancyFetus.pregnancy_id.in_(
                    list(grouped)
                )
            )
            .order_by(
                PregnancyFetus.fetus_number,
                PregnancyFetus.id,
            )
        ).all()

        for fetus in fetuses:

            grouped[fetus.pregnancy_id].append(fetus)

    return {
        "patient_id": patient_id,
        "total": total,
        "page": page,
        "limit": limit,
        "has_next": page * limit < total,
        "pregnancies": [
            serialize_episode(
                episode,
                grouped[episode.id],
            )
            for episode in episodes
        ],
    }
