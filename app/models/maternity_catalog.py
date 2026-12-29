
"""Simulation-only maternity measurement definitions.

This module does not publish definitions to the database.
It contains no diagnostic thresholds or treatment rules.
"""

from types import MappingProxyType


def definition(code, label, category, unit="-"):
    return {
        "code": code,
        "revision": 1,
        "kind": "text" if unit == "-" else "number",
        "unit": unit,
        "category": category,
        "label": label,
    }


FHR = "Fetal heart monitoring"
ULTRASOUND = "Fetal ultrasound and growth"
FETAL = "Fetal examination"
MATERNAL = "Maternal and obstetric examination"
PLACENTA = "Amniotic fluid and placenta"


MATERNITY_DEFINITIONS = [

    definition(
        "fhr_baseline",
        "Baseline fetal heart rate",
        FHR,
        "/min",
    ),

    definition(
        "fhr_baseline_variability",
        "Baseline fetal heart rate variability",
        FHR,
        "/min",
    ),

    definition(
        "fhr_accelerations",
        "Fetal heart rate accelerations",
        FHR,
    ),

    definition(
        "fhr_decelerations",
        "Fetal heart rate decelerations",
        FHR,
    ),

    definition(
        "fhr_deceleration_type",
        "Fetal heart rate deceleration type",
        FHR,
    ),

    definition(
        "fhr_deceleration_duration",
        "Fetal heart rate deceleration duration",
        FHR,
        "s",
    ),

    definition(
        "fhr_monitoring_method",
        "Fetal heart rate monitoring method",
        FHR,
    ),

    definition(
        "fhr_trace_quality",
        "Fetal heart rate trace quality",
        FHR,
    ),

    definition(
        "fhr_monitoring_duration",
        "Fetal heart rate monitoring duration",
        FHR,
        "min",
    ),

    definition(
        "fhr_signal_loss",
        "Fetal heart rate signal loss",
        FHR,
        "%",
    ),

    definition(
        "fetal_biparietal_diameter",
        "Fetal biparietal diameter",
        ULTRASOUND,
        "mm",
    ),

    definition(
        "fetal_head_circumference",
        "Fetal ultrasound head circumference",
        ULTRASOUND,
        "mm",
    ),

    definition(
        "fetal_abdominal_circumference",
        "Fetal ultrasound abdominal circumference",
        ULTRASOUND,
        "mm",
    ),

    definition(
        "fetal_femur_length",
        "Fetal femur length",
        ULTRASOUND,
        "mm",
    ),

    definition(
        "estimated_fetal_weight",
        "Estimated fetal weight",
        ULTRASOUND,
        "g",
    ),

    definition(
        "fetal_crown_rump_length",
        "Fetal crown-rump length",
        ULTRASOUND,
        "mm",
    ),

    definition(
        "fetal_occipitofrontal_diameter",
        "Fetal occipitofrontal diameter",
        ULTRASOUND,
        "mm",
    ),

    definition(
        "fetal_ultrasound_findings",
        "Fetal ultrasound examination notes",
        ULTRASOUND,
    ),

    definition(
        "fetal_lie",
        "Fetal lie",
        FETAL,
    ),

    definition(
        "fetal_position",
        "Fetal position",
        FETAL,
    ),

    definition(
        "fetal_station",
        "Fetal station",
        FETAL,
    ),

    definition(
        "fetal_head_descent",
        "Fetal head descent",
        FETAL,
    ),

    definition(
        "fetal_caput",
        "Caput",
        FETAL,
    ),

    definition(
        "fetal_moulding",
        "Fetal skull moulding",
        FETAL,
    ),

    definition(
        "fetal_movement_count",
        "Fetal movement count",
        FETAL,
        "1",
    ),

    definition(
        "fetal_movement_observation_duration",
        "Fetal movement observation duration",
        FETAL,
        "min",
    ),

    definition(
        "cervical_effacement",
        "Cervical effacement",
        MATERNAL,
        "%",
    ),

    definition(
        "cervical_position",
        "Cervical position",
        MATERNAL,
    ),

    definition(
        "cervical_consistency",
        "Cervical consistency",
        MATERNAL,
    ),

    definition(
        "uterine_resting_tone",
        "Uterine resting tone during labour",
        MATERNAL,
    ),

    definition(
        "uterine_tenderness",
        "Uterine tenderness",
        MATERNAL,
    ),

    definition(
        "maternal_abdominal_examination",
        "Maternal abdominal examination",
        MATERNAL,
    ),

    definition(
        "maternal_headache",
        "Maternal headache documentation",
        MATERNAL,
    ),

    definition(
        "maternal_visual_symptoms",
        "Maternal visual symptoms",
        MATERNAL,
    ),

    definition(
        "maternal_epigastric_pain",
        "Maternal epigastric pain",
        MATERNAL,
    ),

    definition(
        "maternal_fluid_leakage",
        "Maternal fluid leakage",
        MATERNAL,
    ),

    definition(
        "amniotic_fluid_appearance",
        "Amniotic fluid appearance",
        PLACENTA,
    ),

    definition(
        "amniotic_fluid_odour",
        "Amniotic fluid odour",
        PLACENTA,
    ),

    definition(
        "placental_location",
        "Placental location",
        PLACENTA,
    ),

    definition(
        "placental_examination_findings",
        "Placental examination findings",
        PLACENTA,
    ),
]


EXISTING_FETAL_CODES = frozenset({
    "fetal_heart_rate",
    "fetal_movement",
    "fetal_presentation",
})


EXISTING_MATERNAL_CODES = frozenset({
    "maternal_pulse",
    "gestational_age",
    "contractions_per_ten_minutes",
    "contraction_duration",
    "fundal_height",
    "cervical_dilation",
    "membrane_status",
    "contraction_strength",
    "vaginal_bleeding",
    "lochia",
    "uterine_tone",
})


NEW_FETAL_CODES = frozenset(
    row["code"]
    for row in MATERNITY_DEFINITIONS
    if row["category"] in {FHR, ULTRASOUND, FETAL}
)


NEW_MATERNAL_CODES = frozenset(
    row["code"]
    for row in MATERNITY_DEFINITIONS
    if row["category"] == MATERNAL
)


PREGNANCY_CONTEXT_CODES = frozenset(
    row["code"]
    for row in MATERNITY_DEFINITIONS
    if row["category"] == PLACENTA
)


FETAL_CODES = EXISTING_FETAL_CODES | NEW_FETAL_CODES

MATERNAL_CODES = (
    EXISTING_MATERNAL_CODES | NEW_MATERNAL_CODES
)


MATERNITY_CODES = (
    FETAL_CODES
    | MATERNAL_CODES
    | PREGNANCY_CONTEXT_CODES
)


SUBJECT_BY_CODE = MappingProxyType({
    **{code: "fetal" for code in FETAL_CODES},
    **{code: "maternal" for code in MATERNAL_CODES},
    **{
        code: "pregnancy_context"
        for code in PREGNANCY_CONTEXT_CODES
    },
})


def measurement_subject(code: str) -> str:
    """Return the required subject classification."""

    if not isinstance(code, str):
        raise ValueError("Measurement code must be text.")

    try:
        return SUBJECT_BY_CODE[code]
    except KeyError as exc:
        raise ValueError(
            "Unsupported maternity measurement."
        ) from exc


def subject_allowed(code: str, subject: str) -> bool:
    """Fail closed for unknown or unresolved subjects."""

    if not isinstance(code, str):
        return False

    if not isinstance(subject, str):
        return False

    if subject not in ("maternal", "fetal"):
        return False

    return SUBJECT_BY_CODE.get(code) == subject
