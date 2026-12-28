from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone


def calculate_age(
    dob: date,
    *,
    as_of: datetime,
    local_birth_time: time | None = None,
    utc_offset_minutes: int | None = None,
):
    """Calculate calendar age and available elapsed units.

    Calendar age uses the observation timezone.

    Exact elapsed units require both the birth time
    and the birth UTC offset.
    """

    if type(dob) is not date:
        raise TypeError("Expected a date of birth")

    if not isinstance(as_of, datetime) or as_of.utcoffset() is None:
        raise ValueError("Observation requires a timezone")

    clock = local_birth_time
    offset = utc_offset_minutes

    if clock is not None and (
        not isinstance(clock, time)
        or clock.tzinfo is not None
    ):
        raise ValueError(
            "Supply local time and offset separately"
        )

    if offset is not None and (
        clock is None
        or type(offset) is not int
        or not -840 <= offset <= 840
    ):
        raise ValueError(
            "Invalid birth offset or missing birth time"
        )

    elapsed = None
    start = dob

    if clock is not None and offset is not None:

        zone = timezone(
            timedelta(minutes=offset)
        )

        born = datetime.combine(
            dob,
            clock,
            zone,
        )

        elapsed = (
            as_of.astimezone(timezone.utc)
            - born.astimezone(timezone.utc)
        )

        if elapsed < timedelta(0):
            raise ValueError(
                "Observation precedes birth"
            )

        start = born.astimezone(
            as_of.tzinfo
        ).date()

    end = as_of.date()

    if end < start:
        raise ValueError(
            "Observation date precedes birth date"
        )

    months = (
        (end.year - start.year) * 12
        + end.month
        - start.month
    )

    anniversary = min(
        start.day,
        monthrange(end.year, end.month)[1],
    )

    months -= int(end.day < anniversary)

    years, remainder = divmod(months, 12)

    result = dict(
        precision=(
            "timestamp"
            if elapsed is not None
            else "date_only"
        ),
        calendar_days=(end - start).days,
        calendar_months=months,
        years=years,
        remaining_months=remainder,
        minutes=None,
        hours=None,
        days=None,
        weeks=None,
        remaining_days=None,
    )

    if elapsed is not None:

        minutes = elapsed // timedelta(minutes=1)

        weeks, days = divmod(
            elapsed.days,
            7,
        )

        result.update(
            minutes=minutes,
            hours=minutes // 60,
            days=elapsed.days,
            weeks=weeks,
            remaining_days=days,
        )

    return result
