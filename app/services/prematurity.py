"""Synthetic examples only. No scoring or treatment decisions."""

from datetime import timedelta

from app.services.age import calculate_age


def weeks_days(days):
    weeks, extra = divmod(days, 7)

    return dict(
        total_days=days,
        weeks=weeks,
        days=extra,
    )


def gestation_days(weeks, days=0):
    """Convert gestational weeks and extra days into total days."""

    if (
        type(weeks) is not int
        or type(days) is not int
        or not 0 <= days <= 6
    ):
        raise ValueError(
            "Use whole weeks and 0 to 6 additional days"
        )

    total = weeks * 7 + days

    if not 140 <= total <= 314:
        raise ValueError(
            "Outside supported simulation range"
        )

    return total


def perinatal_age(
    dob,
    *,
    as_of,
    gestational_age_days=None,
    local_birth_time=None,
    utc_offset_minutes=None,
):
    """Calculate simulation-only perinatal age information."""

    age = calculate_age(
        dob,
        as_of=as_of,
        local_birth_time=local_birth_time,
        utc_offset_minutes=utc_offset_minutes,
    )

    elapsed = age["days"]

    out = dict(
        simulation_only=True,
        chronological=age,
        gestation=None,
        preterm=None,
        estimated_due_date=None,
        postmenstrual=None,
        corrected=None,
        days_to_term=None,
        status="missing_gestation",
    )

    ga = gestational_age_days

    if ga is None:
        return out

    if type(ga) is not int:
        raise ValueError(
            "Gestational age must be whole days"
        )

    gestation_days(*divmod(ga, 7))

    gap = 280 - ga

    out.update(
        gestation=weeks_days(ga),
        preterm=ga < 259,
        estimated_due_date=(
            dob + timedelta(days=gap)
        ).isoformat(),
    )

    if age["calendar_months"] >= 24:

        out["status"] = "outside_demo_window"

    elif elapsed is None:

        out["status"] = "birth_time_or_offset_missing"

    else:

        out["postmenstrual"] = weeks_days(
            ga + elapsed
        )

        if ga >= 259:

            out["status"] = "not_preterm"

        elif elapsed < gap:

            out.update(
                status="before_40_weeks",
                days_to_term=gap - elapsed,
            )

        else:

            out.update(
                status="corrected",
                corrected=weeks_days(
                    elapsed - gap
                ),
            )

    return out
