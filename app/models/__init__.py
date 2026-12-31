"""WardLight AI database model registration."""

from app.models.patient import Patient
from app.models.observation import ClinicalObservation
from app.models.alert import ClinicalAlert
from app.models.news2 import NEWS2Assessment
from app.models.guideline import ClinicalGuideline
from app.models.ai_assessment import AIAssessment
from app.models.ward_observation import (
    WardMeasurement,
    WardPanel,
    WardReading,
)
from app.models.birth import BirthDetails
from app.models.assessment_context import (
    AssessmentContextRecord,
)


from app.models.pregnancy import PregnancyEpisode


from app.models.fetus import PregnancyFetus


__all__ = [
    "PregnancyFetus",
    "PregnancyEpisode",
    "Patient",
    "ClinicalObservation",
    "ClinicalAlert",
    "NEWS2Assessment",
    "ClinicalGuideline",
    "AIAssessment",
    "WardMeasurement",
    "WardPanel",
    "WardReading",
    "BirthDetails",
    "AssessmentContextRecord",
]



from app.models.maternity_observation import (
    MaternityPanel,
    MaternityReading,
)

__all__ = [
    *__all__,
    "MaternityPanel",
    "MaternityReading",
]

# Simulation-only delivery and newborn records.
from app.models.delivery import (
    BirthOutcome,
    DeliveryEpisode,
    NewbornLink,
)

# Permanent postpartum observation linkage.
from app.models.postpartum import PostpartumLink

from app.models import neonatal as neonatal

from app.models import ward_admissions as ward_admissions
