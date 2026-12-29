"""Scoped maternal and individual fetal observation retrieval."""

from collections import defaultdict
from datetime import datetime, time, timedelta, timezone

import sqlalchemy as sa
from fastapi import HTTPException

from app.models import (
    MaternityPanel,
    MaternityReading,
    PregnancyFetus,
    WardMeasurement,
)
from app.models.maternity_catalog import subject_allowed
from app.services import maternity


P = MaternityPanel.__table__
R = MaternityReading.__table__
F = PregnancyFetus.__table__
W = WardMeasurement.__table__

EAT = timezone(timedelta(hours=3))


def reject(status, message):
    raise HTTPException(status_code=status, detail=message)


def scope(
    db,
    patient_id,
    episode_id,
    subject_type,
    fetus_id,
    start_date=None,
    end_date=None,
):
    maternity.require_patient(db, patient_id)
    maternity.require_episode(db, patient_id, episode_id)

    if subject_type not in ("maternal", "fetal"):
        reject(422, "Invalid observation subject.")

    if subject_type == "maternal" and fetus_id is not None:
        reject(422, "Maternal history cannot include a fetal identity.")

    if subject_type == "fetal":
        if fetus_id is None:
            reject(422, "A fetal identity is required.")

        owned = db.scalar(
            sa.select(F.c.id).where(
                F.c.id == fetus_id,
                F.c.pregnancy_id == episode_id,
            )
        )

        if owned is None:
            reject(404, "Fetal identity not found in this pregnancy.")

    if start_date and end_date and start_date > end_date:
        reject(422, "Start date cannot be after end date.")

    conditions = [
        P.c.patient_id == patient_id,
        P.c.pregnancy_id == episode_id,
        P.c.subject_type == subject_type,
        P.c.simulation_only.is_(True),
        (
            P.c.fetus_id == fetus_id
            if fetus_id is not None
            else P.c.fetus_id.is_(None)
        ),
    ]

    if start_date:
        start = datetime.combine(start_date, time.min, tzinfo=EAT)
        conditions.append(P.c.observed_at >= start)

    if end_date:
        end = datetime.combine(end_date, time.max, tzinfo=EAT)
        conditions.append(P.c.observed_at <= end)

    return conditions


def newest():
    return (
        P.c.observed_at.desc(),
        P.c.created_at.desc(),
        P.c.id.desc(),
    )


def hydrate(db, panels):
    if not panels:
        return []

    ids = [row["id"] for row in panels]

    statement = (
        sa.select(
            R,
            W.c.label.label("measurement_label"),
            W.c.category.label("measurement_category"),
        )
        .select_from(
            R.outerjoin(
                W,
                sa.and_(
                    R.c.code == W.c.code,
                    R.c.revision == W.c.revision,
                    R.c.kind == W.c.kind,
                    R.c.unit == W.c.unit,
                ),
            )
        )
        .where(R.c.panel_id.in_(ids))
        .order_by(R.c.panel_id, R.c.code, R.c.id)
    )

    grouped = defaultdict(list)

    for row in db.execute(statement).mappings():
        reading = dict(row)
        panel_id = reading.pop("panel_id")

        label = reading.pop("measurement_label")
        category = reading.pop("measurement_category")

        reading["label"] = label or reading["code"]
        reading["category"] = category or "Historical measurement"

        grouped[panel_id].append(reading)

    result = []

    for row in panels:
        panel = dict(row)
        panel_id = panel.pop("id")
        readings = grouped[panel_id]

        panel["panel_id"] = panel_id
        panel["reading_count"] = len(readings)
        panel["readings"] = readings

        result.append(panel)

    return result


def history(
    db,
    patient_id,
    episode_id,
    subject_type,
    fetus_id,
    page,
    limit,
    start_date,
    end_date,
):
    conditions = scope(
        db,
        patient_id,
        episode_id,
        subject_type,
        fetus_id,
        start_date,
        end_date,
    )

    total = db.scalar(
        sa.select(sa.func.count())
        .select_from(P)
        .where(*conditions)
    )

    panels = db.execute(
        sa.select(P)
        .where(*conditions)
        .order_by(*newest())
        .offset((page - 1) * limit)
        .limit(limit)
    ).mappings().all()

    return {
        "patient_id": patient_id,
        "pregnancy_id": episode_id,
        "subject_type": subject_type,
        "fetus_id": fetus_id,
        "page": page,
        "limit": limit,
        "total": total,
        "total_pages": (total + limit - 1) // limit,
        "has_next": page * limit < total,
        "items": hydrate(db, panels),
    }


def observation(
    db,
    patient_id,
    episode_id,
    panel_id,
    subject_type,
    fetus_id,
):
    conditions = scope(
        db,
        patient_id,
        episode_id,
        subject_type,
        fetus_id,
    )

    panel = db.execute(
        sa.select(P).where(
            *conditions,
            P.c.id == panel_id,
        )
    ).mappings().one_or_none()

    if panel is None:
        reject(404, "Observation not found for this subject.")

    return hydrate(db, [panel])[0]


def trends(
    db,
    patient_id,
    episode_id,
    subject_type,
    fetus_id,
    code,
    revision,
    limit,
    start_date,
    end_date,
):
    conditions = scope(
        db,
        patient_id,
        episode_id,
        subject_type,
        fetus_id,
        start_date,
        end_date,
    )

    if not subject_allowed(code, subject_type):
        reject(422, "Measurement is unavailable for this subject.")

    definition = db.execute(
        sa.select(W).where(
            W.c.code == code,
            W.c.revision == revision,
        )
    ).mappings().one_or_none()

    if definition is None:
        reject(404, "Measurement revision not found.")

    if definition["kind"] != "number":
        reject(422, "Trends require a numeric measurement.")

    source = P.join(R, P.c.id == R.c.panel_id)

    conditions.extend([
        R.c.code == code,
        R.c.revision == revision,
        R.c.kind == "number",
        R.c.unit == definition["unit"],
    ])

    total = db.scalar(
        sa.select(sa.func.count())
        .select_from(source)
        .where(*conditions)
    )

    rows = db.execute(
        sa.select(
            P.c.id.label("panel_id"),
            R.c.id.label("reading_id"),
            P.c.observed_at,
            R.c.number_value.label("value"),
            R.c.missing_reason,
        )
        .select_from(source)
        .where(*conditions)
        .order_by(*newest())
        .limit(limit)
    ).mappings().all()

    points = [dict(row) for row in reversed(rows)]

    return {
        "patient_id": patient_id,
        "pregnancy_id": episode_id,
        "subject_type": subject_type,
        "fetus_id": fetus_id,
        "code": code,
        "revision": revision,
        "label": definition["label"],
        "unit": definition["unit"],
        "total": total,
        "returned": len(points),
        "truncated": total > len(points),
        "points": points,
    }
