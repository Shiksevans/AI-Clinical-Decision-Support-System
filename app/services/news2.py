"""Synthetic adult cases only. RCP NEWS2 Chart 1 (2017)."""

from decimal import Decimal


BANDS = {
    "heart_rate": (
        (40, 50, 90, 110, 130),
        (3, 1, 0, 1, 2, 3),
    ),

    "respiratory_rate": (
        (8, 11, 20, 24),
        (3, 1, 0, 2, 3),
    ),

    "systolic_bp": (
        (90, 100, 110, 219),
        (3, 2, 1, 0, 3),
    ),

    "temperature_c": (
        (35, 36, 38, 39),
        (3, 1, 0, 1, 2),
    ),
}


def score_demo(
    data,
    *,
    age,
    pregnant,
    scale,
    scale2_confirmed=False,
):
    """Calculate NEWS2 components for synthetic scenarios."""

    # Check population eligibility
    if (
        type(age) is not int
        or age < 18
        or pregnant is not False
    ):
        raise ValueError(
            "Requires a non-pregnant adult demo case"
        )

    # Validate oxygen saturation scale
    if type(scale) is not int or scale not in (1, 2):

        raise ValueError(
            "Specify scale 1 or 2"
        )

    if scale == 2 and scale2_confirmed is not True:

        raise ValueError(
            "Scale 2 eligibility must be documented"
        )

    points = {}

    # Calculate numerical component scores
    for key, (bounds, scores) in BANDS.items():

        x = data.get(key)

        if key == "temperature_c":

            if type(x) not in (int, float, Decimal):
                raise ValueError(key)

            x = Decimal(str(x))

            if (
                not x.is_finite()
                or not 0 < x < 100
                or x * 10 % 1
            ):
                raise ValueError(key)

        elif type(x) is not int or x < 0:

            raise ValueError(key)

        points[key] = scores[
            sum(x > boundary for boundary in bounds)
        ]

    # Extract remaining measurements
    sat = data.get("oxygen_saturation")

    oxygen = data.get("supplemental_oxygen")

    state = data.get("consciousness")

    # Validate oxygen saturation
    if type(sat) is not int or not 0 <= sat <= 100:

        raise ValueError("oxygen_saturation")

    # Validate supplemental oxygen
    if type(oxygen) is not bool:

        raise ValueError("supplemental_oxygen")

    # Validate consciousness
    if state not in ("A", "C", "V", "P", "U"):

        raise ValueError("consciousness")

    # Oxygen saturation Scale 1
    if scale == 1:

        spo2 = sum(
            sat <= boundary
            for boundary in (91, 93, 95)
        )

    # Oxygen saturation Scale 2
    elif sat <= 92:

        spo2 = sum(
            sat <= boundary
            for boundary in (83, 85, 87)
        )

    else:

        spo2 = (
            sum(
                sat >= boundary
                for boundary in (93, 95, 97)
            )
            if oxygen
            else 0
        )

    points["oxygen_saturation"] = spo2

    points["supplemental_oxygen"] = (
        2 if oxygen else 0
    )

    points["consciousness"] = (
        0 if state == "A" else 3
    )

    # Return explainable component breakdown
    return {
        "scale": scale,

        "points": points,

        "total": sum(points.values()),

        "three_point_fields": [
            key
            for key, value in points.items()
            if value == 3
        ],
    }