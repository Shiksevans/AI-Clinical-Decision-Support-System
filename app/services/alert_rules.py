from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping


SOURCE = (
    "Royal College of Physicians, NEWS2 (2017), "
    "Chart 1, component scoring bands. "
    "https://www.nwas.nhs.uk/wp-content/uploads/2019/06/"
    "NEWS2-National-Early-Warning-Score.pdf"
)

VERSION = "demo-1.0"


# NEWS2 individual component scoring bands.
# Each pair contains an inclusive upper bound and points.

BANDS = {
    "heart_rate": (
        "Pulse",
        "bpm",
        (
            (40, 3),
            (50, 1),
            (90, 0),
            (110, 1),
            (130, 2),
            (None, 3),
        ),
    ),

    "respiratory_rate": (
        "Respiratory rate",
        "breaths/min",
        (
            (8, 3),
            (11, 1),
            (20, 0),
            (24, 2),
            (None, 3),
        ),
    ),

    "systolic_bp": (
        "Systolic pressure",
        "mmHg",
        (
            (90, 3),
            (100, 2),
            (110, 1),
            (219, 0),
            (None, 3),
        ),
    ),

    "temperature_c": (
        "Temperature",
        "°C",
        (
            (35, 3),
            (36, 1),
            (38, 0),
            (39, 1),
            (None, 2),
        ),
    ),
}


# Demonstration display priorities.
# These are not official NEWS2 escalation categories.

LABELS = {
    1: "LOW",
    2: "MODERATE",
    3: "HIGH",
}


@dataclass(frozen=True)
class DemoPolicy:
    """Configurable demonstration alert threshold."""

    minimum_points: int = 1

    def __post_init__(self):

        if (
            type(self.minimum_points) is not int
            or self.minimum_points not in LABELS
        ):
            raise ValueError(
                "minimum_points must be 1, 2 or 3"
            )


def component(field, raw):
    """Evaluate a single measurement."""

    if field not in BANDS:
        raise ValueError("Unsupported measurement")

    if (
        isinstance(raw, bool)
        or not isinstance(raw, (int, float, Decimal))
    ):
        raise ValueError(
            f"Missing or nonnumeric {field}"
        )

    value = Decimal(str(raw))

    if not value.is_finite() or value < 0:
        raise ValueError(f"Invalid {field}")

    if field == "temperature_c":

        if (
            not 0 < value < 100
            or value != value.quantize(Decimal("0.1"))
        ):
            raise ValueError(
                "Expected temperature in °C "
                "to one decimal place"
            )

    elif value != value.to_integral_value():
        raise ValueError(
            f"Expected whole number for {field}"
        )

    previous = None

    for upper, points in BANDS[field][2]:

        if upper is None or value <= upper:

            if previous is None:
                condition = f"{field} <= {upper}"

            elif upper is None:
                condition = f"{field} > {previous}"

            else:
                condition = (
                    f"{previous} < {field} <= {upper}"
                )

            return value, points, condition

        previous = upper

    raise ValueError("Incomplete rule table")


def evaluate_demo(
    readings: Mapping,
    *,
    eligible_adult: bool,
    policy: DemoPolicy = DemoPolicy(),
) -> list[dict]:
    """
    Generate explainable component flags.

    Synthetic adult demonstrations only.
    Does not calculate a complete NEWS2 score.
    """

    if eligible_adult is not True:
        raise ValueError(
            "Only explicitly eligible synthetic "
            "adult scenarios supported"
        )

    if not isinstance(policy, DemoPolicy):
        raise ValueError(
            "Expected a validated DemoPolicy"
        )

    alerts = []

    for field, (title, unit, _) in BANDS.items():

        value, points, condition = component(
            field,
            readings.get(field),
        )

        if points < policy.minimum_points:
            continue

        alert = {
            "rule_code": f"DEMO_{field.upper()}",
            "rule_version": (
                f"{VERSION}-min{policy.minimum_points}"
            ),
            "category": "Synthetic component flag",
            "severity": LABELS[points],
            "title": f"{title} flag",
            "measurement": field,
            "measured_value": str(value),
            "unit": unit,
            "trigger_condition": condition,
            "explanation": (
                f"{title} {value} {unit} "
                f"matched {condition}. "
                f"NEWS2 component points = {points}. "
                f"Demo queue minimum = "
                f"{policy.minimum_points}. "
                "Display priority only. "
                "No overall risk assessment."
            ),
            "reference_source": SOURCE,
        }

        alerts.append(alert)

    return alerts