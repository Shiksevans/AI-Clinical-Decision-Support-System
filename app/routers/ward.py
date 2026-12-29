"""WardLight synthetic observation capture. No scores or automatic alerts."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    AwareDatetime,
    model_validator,
    field_validator,
)
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.models.maternity_catalog import MATERNITY_DEFINITIONS


DEDICATED_MATERNITY_CODES = frozenset(
    item["code"] for item in MATERNITY_DEFINITIONS
)


def catalogue_fields(row):
    result = fields(row)
    result["ward_recordable"] = (
        row.code not in DEDICATED_MATERNITY_CODES
    )
    return result

from app.models import Patient, WardMeasurement as M, WardPanel as P, WardReading as R

router = APIRouter(tags=["Ward observations · simulation only"])
DB = Annotated[Session, Depends(get_db)]
Page = Annotated[int, Query(ge=1, le=1000000)]
Limit = Annotated[int, Query(ge=1, le=200)]
Code = Annotated[str, Field(min_length=1, max_length=80)]
Short = Annotated[str, Field(min_length=1, max_length=120)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Reading(Input):
    code: Code
    revision: int = Field(default=1, ge=1, le=2147483647, strict=True)
    unit: str = Field(
        min_length=1, max_length=30, description="Exact catalogue unit. Use - for text."
    )
    number_value: Decimal | None = Field(
        default=None, allow_inf_nan=False, max_digits=30, decimal_places=12
    )
    text_value: str | None = Field(default=None, min_length=1, max_length=4000)
    missing_reason: str | None = Field(default=None, min_length=1, max_length=200)
    subject_ref: Code = "patient"
    method: Short | None = None
    body_site: Short | None = None
    device: Short | None = None
    interval_start: AwareDatetime | None = None
    notes: str | None = Field(default=None, max_length=3000)

    @field_validator("number_value", mode="before")
    @classmethod
    def no_boolean(cls, v):
        if isinstance(v, bool):
            raise ValueError("Expected a number")
        return v

    @model_validator(mode="after")
    def exclusive(self):
        if (
            sum(
                x is not None
                for x in (self.number_value, self.text_value, self.missing_reason)
            )
            != 1
        ):
            raise ValueError("Supply exactly one value or a reason for its absence")
        return self


class Panel(Input):
    simulation_only: Literal[True]
    recorded_by: Short
    setting: str = Field(min_length=1, max_length=100)
    observed_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    context: dict[Code, Short] = Field(default_factory=dict, max_length=30)
    readings: list[Reading] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def times(self):
        if self.observed_at > datetime.now(timezone.utc):
            raise ValueError("Future observation")
        if any(
            r.interval_start and r.interval_start > self.observed_at
            for r in self.readings
        ):
            raise ValueError("Interval starts after observation")
        return self


def fields(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


def patient(db, pid, writing=False):
    stmt = select(Patient.id, Patient.is_active).where(Patient.id == pid)
    row = db.execute(stmt.with_for_update() if writing else stmt).first()
    if row is None:
        raise HTTPException(404, "Patient not found")
    if writing and not row.is_active:
        raise HTTPException(409, "Inactive patient")


def window(db, stmt, page, limit):
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    return dict(
        total=total,
        page=page,
        limit=limit,
        has_next=total > page * limit,
        has_previous=page > 1,
    ), stmt.offset((page - 1) * limit).limit(limit)


def catalogue(db, category, page, limit, q=None):
    stmt = select(M)
    if category:
        stmt = stmt.where(M.category == category)
    if q is not None:
        if not q.strip():
            raise HTTPException(422, "Empty search")
        stmt = stmt.where(
            or_(
                *(
                    c.icontains(q.strip(), autoescape=True)
                    for c in (M.label, M.code, M.category)
                )
            )
        )
    meta, stmt = window(
        db, stmt.order_by(M.category, M.code, M.revision.desc()), page, limit
    )
    return {**meta, "items": [catalogue_fields(r) for r in db.scalars(stmt)]}


@router.get("/measurements/")
def definitions(db: DB, category: str | None = None, page: Page = 1, limit: Limit = 50):
    return catalogue(db, category, page, limit)


@router.get("/measurements/categories")
def categories(db: DB):
    return [
        {"category": name, "count": n}
        for name, n in db.execute(
            select(M.category, func.count()).group_by(M.category).order_by(M.category)
        )
    ]


@router.get("/measurements/search")
def search(
    db: DB,
    q: Annotated[str, Query(min_length=1, max_length=120)],
    category: str | None = None,
    page: Page = 1,
    limit: Limit = 50,
):
    return catalogue(db, category, page, limit, q)


@router.get("/measurements/{code}")
def definition(
    code: str,
    db: DB,
    revision: Annotated[int, Query(ge=1, le=2147483647)] | None = None,
):
    stmt = select(M).where(M.code == code)
    if revision is not None:
        stmt = stmt.where(M.revision == revision)
    row = db.scalar(stmt.order_by(M.revision.desc()))
    if not row:
        raise HTTPException(404, "Unknown measurement or revision")
    return catalogue_fields(row)


def expand(db, panels):
    result = {p.id: {**fields(p), "readings": []} for p in panels}
    if result:
        for r in db.scalars(
            select(R)
            .where(R.panel_id.in_(list(result)))
            .order_by(R.code, R.subject_ref, R.id)
        ):
            result[r.panel_id]["readings"].append(fields(r))
    return list(result.values())


@router.post("/patients/{patient_id}/panels", status_code=201)
def record(patient_id: UUID, body: Panel, db: DB):
    """Save a fictional panel atomically. Validates storage types and units, not clinical ranges."""
    try:
        patient(db, patient_id, True)

        restricted = sorted({
            item.code
            for item in body.readings
            if item.code in DEDICATED_MATERNITY_CODES
        })

        if restricted:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": (
                        "These measurements require dedicated "
                        "maternity recording."
                    ),
                    "codes": restricted,
                },
            )

        lookup = {
            (m.code, m.revision): m
            for m in db.scalars(
                select(M).where(M.code.in_({r.code for r in body.readings}))
            )
        }
        panel = P(patient_id=patient_id, **body.model_dump(exclude={"readings"}))
        db.add(panel)
        db.flush()
        for i, r in enumerate(body.readings):
            m = lookup.get((r.code, r.revision))
            if (
                not m
                or m.unit != r.unit
                or (r.number_value is not None and m.kind != "number")
                or (r.text_value is not None and m.kind != "text")
            ):
                raise HTTPException(
                    422,
                    f"Reading {i + 1} ({r.code}): check code, revision, unit and value type",
                )
            item = r.model_dump()
            if r.interval_start:
                item["interval_start"] = r.interval_start.astimezone(timezone.utc)
            db.add(R(panel_id=panel.id, kind=m.kind, **item))
        db.flush()
        result = expand(db, [panel])[0]
        db.commit()
        return result
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Database constraint rejected panel") from exc
    except Exception:
        db.rollback()
        raise


@router.get("/panels/{panel_id}")
def detail(panel_id: UUID, db: DB):
    p = db.get(P, panel_id)
    if not p:
        raise HTTPException(404, "Panel not found")
    return expand(db, [p])[0]


@router.get("/patients/{patient_id}/panels")
def panels(
    patient_id: UUID,
    db: DB,
    page: Page = 1,
    limit: Limit = 20,
    setting: str | None = None,
):
    patient(db, patient_id)
    stmt = select(P).where(P.patient_id == patient_id)
    if setting:
        stmt = stmt.where(P.setting == setting)
    meta, stmt = window(
        db, stmt.order_by(P.observed_at.desc(), P.id.desc()), page, limit
    )
    return {**meta, "patient_id": patient_id, "panels": expand(db, db.scalars(stmt))}


def history(db, pid, code, revision, subject, page, limit, trend):
    patient(db, pid)
    m = definition(code, db, revision)
    if trend and m["kind"] != "number":
        raise HTTPException(422, "Trends require a numeric measurement")
    stmt = (
        select(R, P.observed_at)
        .join(P, P.id == R.panel_id)
        .where(P.patient_id == pid, R.code == code, R.revision == revision)
    )
    if subject is not None:
        stmt = stmt.where(R.subject_ref == subject)
    meta, stmt = window(
        db, stmt.order_by(P.observed_at.desc(), R.id.desc()), page, limit
    )
    rows = [{**fields(r), "observed_at": t} for r, t in db.execute(stmt)]
    return {
        **meta,
        "patient_id": pid,
        "measurement": m,
        ("points" if trend else "readings"): rows[::-1] if trend else rows,
    }


@router.get("/patients/{patient_id}/readings/{code}")
def readings(
    patient_id: UUID,
    code: str,
    db: DB,
    subject_ref: Code | None = None,
    page: Page = 1,
    limit: Limit = 50,
    revision: Annotated[int, Query(ge=1, le=2147483647)] = 1,
):
    return history(db, patient_id, code, revision, subject_ref, page, limit, False)


@router.get("/patients/{patient_id}/readings/{code}/trends")
def trends(
    patient_id: UUID,
    code: str,
    db: DB,
    subject_ref: Code = "patient",
    page: Page = 1,
    limit: Limit = 50,
    revision: Annotated[int, Query(ge=1, le=2147483647)] = 1,
):
    """Newest page first, chronological within each page. Missing values remain gaps."""
    return history(db, patient_id, code, revision, subject_ref, page, limit, True)
