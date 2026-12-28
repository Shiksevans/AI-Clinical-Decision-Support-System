"""WardLight AI database model registration."""





from app.models.patient import Patient





from app.models.observation import ClinicalObservation





from app.models.alert import ClinicalAlert





from app.models.news2 import NEWS2Assessment





from app.models.guideline import ClinicalGuideline





from app.models.ai_assessment import AIAssessment








__all__ = [


    "Patient",


    "ClinicalObservation",


    "ClinicalAlert",


    "NEWS2Assessment",


    "ClinicalGuideline",


    "AIAssessment",


]



from app.models.ward_observation import WardMeasurement, WardPanel, WardReading



__all__ = [*__all__, "WardMeasurement", "WardPanel", "WardReading"]

from app.models.birth import BirthDetails

__all__ = [*__all__, "BirthDetails"]
