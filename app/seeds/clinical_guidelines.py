from datetime import date
from urllib.parse import quote

from sqlalchemy import select

from app.database import SessionLocal, engine
from app.models import ClinicalGuideline
from app.schemas.guideline import GuidelineCreate


KENYA_GUIDELINE_FILE = (
    "Clinical Guidelines for Management Level 4 Primary "
    "Care Hospitals Level 5 Secondary Hospitals Level 6 "
    "Tertiary Hospitals – National Hospitals.pdf"
)


GUIDELINES = [

    # 1. Royal College of Physicians NEWS2

    {
        "guideline_code": "RCP-NEWS2",

        "title": "National Early Warning Score 2",

        "category": "Clinical Deterioration",

        "version": "2017",

        "organization": (
            "Royal College of Physicians"
        ),

        "summary": (
            "Provides a standardized framework for "
            "assessing physiological measurements "
            "and recognizing acute deterioration. "
            "Includes individual component scoring "
            "and aggregate assessment."
        ),

        "applicability": (
            "Eligible adult patients in supported "
            "acute healthcare settings."
        ),

        "limitations": (
            "Population eligibility and oxygen scale "
            "selection require careful assessment. "
            "Clinical judgement remains essential."
        ),

        "source_url": (
            "https://www.rcp.ac.uk/resources/"
            "national-early-warning-score-news-2/"
        ),

        "publication_date": date(2017, 12, 19),
    },

    # 2. NICE Clinical Guideline CG50

    {
        "guideline_code": "NICE-CG50",

        "title": (
            "Acutely Ill Adults in Hospital: "
            "Recognition and Response to Deterioration"
        ),

        "category": "Patient Monitoring",

        "version": "CG50",

        "organization": (
            "National Institute for Health and "
            "Care Excellence"
        ),

        "summary": (
            "Describes approaches to monitoring adult "
            "hospital patients, recognizing physiological "
            "deterioration and organizing appropriate "
            "clinical review."
        ),

        "applicability": (
            "Adult patients receiving care in "
            "acute hospital settings."
        ),

        "limitations": (
            "Application depends on clinical context, "
            "trained healthcare personnel and local "
            "escalation procedures."
        ),

        "source_url": (
            "https://www.nice.org.uk/guidance/cg50"
        ),

        "publication_date": date(2007, 7, 25),
    },

    # 3. WHO hypertension guideline

    {
        "guideline_code": "WHO-HTN",

        "title": (
            "Guideline for the Pharmacological "
            "Treatment of Hypertension in Adults"
        ),

        "category": "Cardiovascular Health",

        "version": "2021",

        "organization": "World Health Organization",

        "summary": (
            "Provides an evidence-based reference "
            "for the organization of pharmacological "
            "hypertension management and follow-up "
            "in adult healthcare."
        ),

        "applicability": (
            "Adults with appropriately established "
            "hypertension, within the population "
            "covered by the source guideline."
        ),

        "limitations": (
            "Individual treatment decisions require "
            "clinical assessment, diagnostic confirmation "
            "and consideration of relevant conditions."
        ),

        "source_url": (
            "https://www.who.int/publications/"
            "i/item/9789240033986"
        ),

        "publication_date": None,
    },

    # 4. WHO and ICRC Basic Emergency Care

    {
        "guideline_code": "WHO-BEC",

        "title": (
            "Basic Emergency Care: Approach to "
            "the Acutely Ill and Injured"
        ),

        "category": "Emergency Care",

        "version": "BEC",

        "organization": (
            "World Health Organization and "
            "International Committee of the Red Cross"
        ),

        "summary": (
            "Educational reference covering a systematic "
            "approach to initial assessment and "
            "management of acute illness and injury."
        ),

        "applicability": (
            "First-contact healthcare workers managing "
            "acute illness and injury."
        ),

        "limitations": (
            "Requires appropriate clinical training "
            "and adaptation to available resources "
            "and local emergency procedures."
        ),

        "source_url": (
            "https://www.who.int/publications/i/item/"
            "basic-emergency-care-approach-to-the-"
            "acutely-ill-and-injured"
        ),

        "publication_date": None,
    },

    # 5. Kenya Ministry of Health

    {
        "guideline_code": "KE-MOH-CG3",

        "title": (
            "Kenya Clinical Guidelines for Management "
            "and Referral of Common Conditions "
            "at Levels 4, 5 and 6"
        ),

        "category": "Kenya Clinical Guidelines",

        "version": "2024-Volume-3",

        "organization": (
            "Ministry of Health Kenya"
        ),

        "summary": (
            "Kenyan national reference covering "
            "management and referral of common "
            "conditions across primary, secondary "
            "and tertiary hospital settings."
        ),

        "applicability": (
            "Kenyan Level 4, Level 5 and Level 6 "
            "hospital facilities."
        ),

        "limitations": (
            "Use requires consideration of facility "
            "level, available clinical resources, "
            "current national policy and applicable "
            "local protocols."
        ),

        "source_url": (
            "https://health.go.ke/sites/default/"
            "files/2025-04/"
            + quote(KENYA_GUIDELINE_FILE)
        ),

        "publication_date": None,
    },
]


def seed_guidelines(db):
    """Insert missing guideline versions."""

    inserted = 0
    skipped = 0

    for item in GUIDELINES:

        validated = GuidelineCreate.model_validate(item)

        existing = db.scalar(
            select(ClinicalGuideline).where(
                ClinicalGuideline.guideline_code
                == validated.guideline_code,

                ClinicalGuideline.version
                == validated.version,
            )
        )

        if existing is not None:

            print(
                f"[SKIPPED] {validated.guideline_code}"
            )

            skipped += 1
            continue

        values = validated.model_dump()

        values["source_url"] = str(
            validated.source_url
        )

        guideline = ClinicalGuideline(
            **values,
            status="DRAFT",
        )

        db.add(guideline)

        db.flush()

        print(
            f"[STAGED] {validated.guideline_code}"
        )

        inserted += 1

    return {
        "inserted": inserted,
        "skipped": skipped,
        "total": len(GUIDELINES),
    }


def main():
    """Populate the educational guideline library."""

    print("=" * 55)

    print("WardLight AI - Clinical Guidelines Library")

    print("=" * 55)

    try:

        with SessionLocal.begin() as db:

            result = seed_guidelines(db)

        print("-" * 55)

        print(
            f"References processed: {result['total']}"
        )

        print(
            f"New guidelines inserted: {result['inserted']}"
        )

        print(
            f"Existing guidelines skipped: {result['skipped']}"
        )

        print("Status: DRAFT")

        print("Database seeding completed successfully.")

        print("=" * 55)

    finally:

        engine.dispose()


if __name__ == "__main__":

    main()