"""Postpartum database safeguards against the fully migrated schema.

Only synthetic records in a verified temporary PostgreSQL cluster.
No clinical interpretation, scoring or treatment recommendations.
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError

from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode
from app.models.fetus import PregnancyFetus
from app.models.delivery import DeliveryEpisode, BirthOutcome
from app.models.maternity_observation import (
    MaternityPanel,
    MaternityReading,
)
from app.models.postpartum import PostpartumLink


def run_postpartum_database_checks(
    engine,
    *,
    data_directory,
    show=print,
):
    """Exercise actual PostgreSQL triggers and constraints."""

    expected_directory = Path(data_directory).resolve()

    if engine.dialect.name != "postgresql":
        raise RuntimeError("PostgreSQL is required.")

    if not expected_directory.parent.name.startswith(
        "wardlight_postpartum_"
    ):
        raise RuntimeError("Unrecognized isolated cluster.")

    if not (expected_directory / "PG_VERSION").is_file():
        raise RuntimeError("Missing PostgreSQL cluster marker.")

    if not (expected_directory / "postmaster.pid").is_file():
        raise RuntimeError("Temporary PostgreSQL cluster inactive.")

    if engine.url.host != "127.0.0.1":
        raise RuntimeError("Unexpected database host.")

    if engine.url.database != "wardlight_postpartum_test":
        raise RuntimeError("Unexpected database name.")

    passed = []

    def require(condition, label):
        if not condition:
            show("FAIL | " + label)
            raise AssertionError(label)

        passed.append(label)
        show(f"PASS | {len(passed):02d} | {label}")

    patients = Patient.__table__
    pregnancies = PregnancyEpisode.__table__
    fetuses = PregnancyFetus.__table__
    deliveries = DeliveryEpisode.__table__
    outcomes = BirthOutcome.__table__
    panels = MaternityPanel.__table__
    readings = MaternityReading.__table__
    links = PostpartumLink.__table__

    with engine.connect() as connection:

        info = connection.execute(
            sa.text("""
                SELECT
                    current_database() AS database_name,
                    inet_server_port() AS port,
                    current_setting('data_directory') AS directory
            """)
        ).mappings().one()

        require(
            info["database_name"] == "wardlight_postpartum_test",
            "Isolated database identity",
        )

        require(
            info["port"] == engine.url.port,
            "Isolated PostgreSQL port",
        )

        require(
            Path(info["directory"]).resolve()
            == expected_directory,
            "Exact isolated cluster directory",
        )

        require(
            connection.scalar(
                sa.text("SELECT version_num FROM alembic_version")
            ) == "pp228124d803",
            "Correct migrated schema revision",
        )

        for table in (patients, deliveries, panels, readings, links):

            require(
                connection.scalar(
                    sa.select(sa.func.count()).select_from(table)
                ) == 0,
                "Initially empty table: " + table.name,
            )

    now = datetime.now(timezone.utc)
    completed_at = now - timedelta(hours=2)
    started_at = completed_at - timedelta(hours=1)

    with engine.connect() as connection:

        transaction = connection.begin()

        try:

            connection.exec_driver_sql(
                "SET LOCAL lock_timeout = '5s'"
            )

            connection.exec_driver_sql(
                "SET LOCAL statement_timeout = '30s'"
            )

            def fixture(status="completed"):

                patient_id = uuid4()
                pregnancy_id = uuid4()
                fetus_id = uuid4()
                delivery_id = uuid4()

                connection.execute(
                    patients.insert().values(
                        id=patient_id,
                        medical_record_number=(
                            "MRN-" + uuid4().hex[:16]
                        ),
                        first_name="Synthetic",
                        last_name="Postpartum",
                        sex="Female",
                        date_of_birth=date(1990, 1, 1),
                    )
                )

                connection.execute(
                    pregnancies.insert().values(
                        id=pregnancy_id,
                        patient_id=patient_id,
                        status="active",
                        fetal_count=1,
                        last_menstrual_period=(
                            now.date() - timedelta(days=280)
                        ),
                        recorded_by="Synthetic test",
                        simulation_only=True,
                    )
                )

                connection.execute(
                    fetuses.insert().values(
                        id=fetus_id,
                        pregnancy_id=pregnancy_id,
                        fetus_number=1,
                        identifier_label="Synthetic Baby A",
                        status="active",
                        recorded_by="Synthetic test",
                        simulation_only=True,
                    )
                )

                connection.execute(
                    deliveries.insert().values(
                        id=delivery_id,
                        patient_id=patient_id,
                        pregnancy_id=pregnancy_id,
                        recorded_by="Synthetic test",
                        idempotency_key=uuid4(),
                        simulation_only=True,
                    )
                )

                if status in ("in_progress", "completed"):

                    connection.execute(
                        deliveries.update()
                        .where(deliveries.c.id == delivery_id)
                        .values(
                            status="in_progress",
                            started_at=started_at,
                        )
                    )

                if status == "completed":

                    connection.execute(
                        outcomes.insert().values(
                            patient_id=patient_id,
                            pregnancy_id=pregnancy_id,
                            delivery_id=delivery_id,
                            fetus_id=fetus_id,
                            birth_order=1,
                            birth_at=completed_at,
                            outcome_code="synthetic",
                            recorded_by="Synthetic test",
                            idempotency_key=uuid4(),
                            simulation_only=True,
                        )
                    )

                    connection.execute(
                        deliveries.update()
                        .where(deliveries.c.id == delivery_id)
                        .values(
                            status="completed",
                            completed_at=completed_at,
                        )
                    )

                return {
                    "patient_id": patient_id,
                    "pregnancy_id": pregnancy_id,
                    "fetus_id": fetus_id,
                    "delivery_id": delivery_id,
                }

            def add_reading(panel_id, code="maternal_pulse"):

                values = {
                    "id": uuid4(),
                    "panel_id": panel_id,
                    "code": code,
                    "revision": 1,
                }

                if code in (
                    "maternal_pulse",
                    "fetal_heart_rate",
                ):
                    values.update(
                        kind="number",
                        unit="/min",
                        number_value=82,
                    )

                elif code == "cervical_effacement":

                    values.update(
                        kind="number",
                        unit="%",
                        number_value=50,
                    )

                else:

                    values.update(
                        kind="text",
                        unit="-",
                        text_value="Synthetic documentation",
                    )

                connection.execute(
                    readings.insert().values(**values)
                )

                return values["id"]

            def panel(
                owner,
                *,
                observed_at=None,
                subject_type="maternal",
                codes=("maternal_pulse",),
            ):

                panel_id = uuid4()

                connection.execute(
                    panels.insert().values(
                        id=panel_id,
                        patient_id=owner["patient_id"],
                        pregnancy_id=owner["pregnancy_id"],
                        fetus_id=(
                            owner["fetus_id"]
                            if subject_type == "fetal"
                            else None
                        ),
                        subject_type=subject_type,
                        observed_at=(
                            observed_at
                            if observed_at is not None
                            else completed_at + timedelta(minutes=15)
                        ),
                        recorded_by="Synthetic test",
                        setting="Postpartum simulation",
                        simulation_only=True,
                    )
                )

                for code in codes:
                    add_reading(panel_id, code)

                return panel_id

            def link_values(owner, panel_id, **changes):

                values = {
                    "id": uuid4(),
                    "patient_id": owner["patient_id"],
                    "pregnancy_id": owner["pregnancy_id"],
                    "delivery_id": owner["delivery_id"],
                    "panel_id": panel_id,
                    "subject_type": "maternal",
                    "idempotency_key": uuid4(),
                    "simulation_only": True,
                }

                values.update(changes)

                return values

            def insert_link(values):

                connection.execute(
                    links.insert().values(**values)
                )

            def link_count():

                return connection.scalar(
                    sa.select(sa.func.count())
                    .select_from(links)
                )

            def reject(
                label,
                statement,
                *,
                sqlstate,
                message=None,
                constraint=None,
            ):

                before = link_count()

                savepoint = connection.begin_nested()

                try:

                    connection.execute(statement)

                except IntegrityError as exc:

                    original = exc.orig

                    actual_state = getattr(
                        original,
                        "sqlstate",
                        None,
                    )

                    diagnostic = getattr(
                        original,
                        "diag",
                        None,
                    )

                    actual_message = getattr(
                        diagnostic,
                        "message_primary",
                        str(original),
                    )

                    actual_constraint = getattr(
                        diagnostic,
                        "constraint_name",
                        None,
                    )

                    savepoint.rollback()

                    require(
                        actual_state == sqlstate,
                        label + " SQLSTATE " + sqlstate,
                    )

                    if message is not None:

                        require(
                            message in actual_message,
                            label + " expected trigger reason",
                        )

                    if constraint is not None:

                        require(
                            actual_constraint == constraint,
                            label + " expected unique constraint",
                        )

                    require(
                        link_count() == before,
                        label + " no partial linkage",
                    )

                else:

                    savepoint.rollback()

                    raise AssertionError(
                        "Unexpectedly accepted: " + label
                    )

            def reject_link(
                label,
                values,
                *,
                sqlstate="23514",
                message=None,
                constraint=None,
            ):

                reject(
                    label,
                    links.insert().values(**values),
                    sqlstate=sqlstate,
                    message=message,
                    constraint=constraint,
                )

            show("\n========== VALID RECORDS ==========")

            mother = fixture()
            other = fixture()
            draft = fixture("draft")
            active = fixture("in_progress")

            first_panel = panel(mother)

            first = link_values(mother, first_panel)

            insert_link(first)

            require(
                link_count() == 1,
                "Valid maternal pulse linkage accepted",
            )

            all_codes = (
                "maternal_pulse",
                "vaginal_bleeding",
                "lochia",
                "uterine_tone",
            )

            full_panel = panel(
                mother,
                codes=all_codes,
            )

            insert_link(
                link_values(mother, full_panel)
            )

            stored_codes = set(
                connection.scalars(
                    sa.select(readings.c.code)
                    .where(readings.c.panel_id == full_panel)
                )
            )

            require(
                stored_codes == set(all_codes),
                "All four postpartum measurements preserved",
            )

            exact_panel = panel(
                mother,
                observed_at=completed_at,
            )

            insert_link(
                link_values(mother, exact_panel)
            )

            require(
                link_count() == 3,
                "Exact completion timestamp accepted",
            )

            show("\n========== TIMESTAMP SAFEGUARDS ==========")

            reject_link(
                "Observation before completion",
                link_values(
                    mother,
                    panel(
                        mother,
                        observed_at=(
                            completed_at - timedelta(seconds=1)
                        ),
                    ),
                ),
                message="precedes delivery completion",
            )

            reject_link(
                "Future observation",
                link_values(
                    mother,
                    panel(
                        mother,
                        observed_at=now + timedelta(days=1),
                    ),
                ),
                message="cannot be in the future",
            )

            show("\n========== DELIVERY SAFEGUARDS ==========")

            for owner, label in (
                (draft, "Draft delivery"),
                (active, "In-progress delivery"),
            ):

                reject_link(
                    label,
                    link_values(owner, panel(owner)),
                    message="requires a completed simulation delivery",
                )

            show("\n========== OWNERSHIP SAFEGUARDS ==========")

            reject_link(
                "Incorrect patient",
                link_values(
                    mother,
                    first_panel,
                    patient_id=other["patient_id"],
                ),
                sqlstate="23503",
                message="delivery ownership mismatch",
            )

            reject_link(
                "Incorrect pregnancy",
                link_values(
                    mother,
                    first_panel,
                    pregnancy_id=other["pregnancy_id"],
                ),
                sqlstate="23503",
                message="delivery ownership mismatch",
            )

            reject_link(
                "Incorrect delivery",
                link_values(
                    mother,
                    first_panel,
                    delivery_id=other["delivery_id"],
                ),
                sqlstate="23503",
                message="delivery ownership mismatch",
            )

            reject_link(
                "Cross-pregnancy observation panel",
                link_values(mother, panel(other)),
                sqlstate="23503",
                message="panel ownership mismatch",
            )

            show("\n========== SUBJECT AND CONTEXT ==========")

            fetal_panel = panel(
                mother,
                subject_type="fetal",
            )

            reject_link(
                "Fetal observation panel",
                link_values(mother, fetal_panel),
                message="requires a maternal simulation panel",
            )

            reject_link(
                "Non-simulation linkage",
                link_values(
                    mother,
                    panel(mother),
                    simulation_only=False,
                ),
                message="Invalid postpartum linkage context",
            )

            reject_link(
                "Non-maternal linkage",
                link_values(
                    mother,
                    panel(mother),
                    subject_type="fetal",
                ),
                message="Invalid postpartum linkage context",
            )

            show("\n========== MEASUREMENT SAFEGUARDS ==========")

            reject_link(
                "Empty observation panel",
                link_values(
                    mother,
                    panel(mother, codes=()),
                ),
                message="requires at least one reading",
            )

            for code in (
                "fetal_heart_rate",
                "cervical_effacement",
            ):

                reject_link(
                    "Unsupported measurement " + code,
                    link_values(
                        mother,
                        panel(mother, codes=(code,)),
                    ),
                    message="Unsupported postpartum measurement",
                )

            reject_link(
                "Mixed supported and unsupported measurements",
                link_values(
                    mother,
                    panel(
                        mother,
                        codes=(
                            "maternal_pulse",
                            "cervical_effacement",
                        ),
                    ),
                ),
                message="Unsupported postpartum measurement",
            )

            show("\n========== DUPLICATE PROTECTION ==========")

            reject_link(
                "Duplicate panel linkage",
                link_values(mother, first_panel),
                sqlstate="23505",
                constraint="uq_postpartum_panel",
            )

            reject_link(
                "Duplicate idempotency key",
                link_values(
                    mother,
                    panel(mother),
                    idempotency_key=first["idempotency_key"],
                ),
                sqlstate="23505",
                constraint="uq_postpartum_request",
            )

            show("\n========== POSTPARTUM IMMUTABILITY CHECKS ==========")

            original_link = connection.execute(
                sa.select(links)
                .where(links.c.id == first["id"])
            ).mappings().one()

            original_panel = connection.execute(
                sa.select(panels)
                .where(panels.c.id == first_panel)
            ).mappings().one()

            original_reading = connection.execute(
                sa.select(readings)
                .where(readings.c.panel_id == first_panel)
            ).mappings().one()

            reading_id = original_reading["id"]

            immutable_operations = [
                (
                    "Change postpartum request identity",
                    links.update()
                    .where(links.c.id == first["id"])
                    .values(idempotency_key=uuid4()),
                ),
                (
                    "Change postpartum delivery identity",
                    links.update()
                    .where(links.c.id == first["id"])
                    .values(delivery_id=other["delivery_id"]),
                ),
                (
                    "Delete postpartum linkage",
                    links.delete()
                    .where(links.c.id == first["id"]),
                ),
                (
                    "Change linked observation timestamp",
                    panels.update()
                    .where(panels.c.id == first_panel)
                    .values(
                        observed_at=completed_at
                        + timedelta(minutes=30)
                    ),
                ),
                (
                    "Change linked patient",
                    panels.update()
                    .where(panels.c.id == first_panel)
                    .values(patient_id=other["patient_id"]),
                ),
                (
                    "Change linked pregnancy",
                    panels.update()
                    .where(panels.c.id == first_panel)
                    .values(pregnancy_id=other["pregnancy_id"]),
                ),
                (
                    "Change linked simulation context",
                    panels.update()
                    .where(panels.c.id == first_panel)
                    .values(simulation_only=False),
                ),
                (
                    "Change finalized measurement",
                    readings.update()
                    .where(readings.c.id == reading_id)
                    .values(number_value=99),
                ),
                (
                    "Delete finalized measurement",
                    readings.delete()
                    .where(readings.c.id == reading_id),
                ),
                (
                    "Add measurement to finalized panel",
                    readings.insert().values(
                        id=uuid4(),
                        panel_id=first_panel,
                        code="lochia",
                        revision=1,
                        kind="text",
                        unit="-",
                        text_value="Synthetic additional reading",
                    ),
                ),
                (
                    "Change original delivery completion",
                    deliveries.update()
                    .where(
                        deliveries.c.id == mother["delivery_id"]
                    )
                    .values(
                        completed_at=completed_at
                        + timedelta(minutes=1)
                    ),
                ),
            ]

            for label, statement in immutable_operations:

                reject(
                    label,
                    statement,
                    sqlstate="23514",
                )

            require(
                dict(connection.execute(
                    sa.select(links)
                    .where(links.c.id == first["id"])
                ).mappings().one()) == dict(original_link),
                "Original postpartum linkage unchanged",
            )

            require(
                dict(connection.execute(
                    sa.select(panels)
                    .where(panels.c.id == first_panel)
                ).mappings().one()) == dict(original_panel),
                "Original observation panel unchanged",
            )

            require(
                dict(connection.execute(
                    sa.select(readings)
                    .where(readings.c.id == reading_id)
                ).mappings().one()) == dict(original_reading),
                "Original measurement unchanged",
            )

            show("\n========== DELIVERY CORRECTION COMPATIBILITY ==========")

            from app.services.delivery_corrections import (
                correct_delivery_records,
                DeliveryCorrectionError,
            )

            correction = correct_delivery_records(
                connection,
                patient_id=mother["patient_id"],
                pregnancy_id=mother["pregnancy_id"],
                delivery_id=mother["delivery_id"],
                scope="delivery",
                corrected_by="Synthetic reviewer",
                reason="Postpartum history preservation test",
            )

            require(
                correction.delivery_invalidated,
                "Delivery correction accepted",
            )

            corrected_delivery = connection.execute(
                sa.select(deliveries)
                .where(
                    deliveries.c.id == mother["delivery_id"]
                )
            ).mappings().one()

            require(
                corrected_delivery["status"]
                == "entered_in_error",
                "Delivery marked entered in error",
            )

            require(
                corrected_delivery["completed_at"]
                == completed_at,
                "Original completion timestamp preserved",
            )

            require(
                corrected_delivery["entered_in_error_by"]
                == "Synthetic reviewer",
                "Correction reviewer preserved",
            )

            require(
                corrected_delivery["entered_in_error_reason"]
                == "Postpartum history preservation test",
                "Correction reason preserved",
            )

            require(
                corrected_delivery["entered_in_error_at"]
                == correction.corrected_at,
                "Correction timestamp preserved",
            )

            historical_links = connection.execute(
                sa.select(links)
                .where(
                    links.c.delivery_id == mother["delivery_id"]
                )
            ).mappings().all()

            require(
                len(historical_links) == 3,
                "All three historical postpartum links retained",
            )

            require(
                {
                    row["panel_id"]
                    for row in historical_links
                } == {
                    first_panel,
                    full_panel,
                    exact_panel,
                },
                "Original observation identities preserved",
            )

            reject_link(
                "New recording against invalidated delivery",
                link_values(mother, panel(mother)),
                message="requires a completed simulation delivery",
            )

            try:

                correct_delivery_records(
                    connection,
                    patient_id=mother["patient_id"],
                    pregnancy_id=mother["pregnancy_id"],
                    delivery_id=mother["delivery_id"],
                    scope="delivery",
                    corrected_by="Second synthetic reviewer",
                    reason="Duplicate correction test",
                )

            except DeliveryCorrectionError as exc:

                require(
                    exc.code == "delivery_already_invalidated",
                    "Duplicate delivery correction rejected",
                )

            else:

                raise AssertionError(
                    "Duplicate correction unexpectedly accepted"
                )

            show("\n========== REPLACEMENT DELIVERY ISOLATION ==========")

            replacement_id = uuid4()

            connection.execute(
                deliveries.insert().values(
                    id=replacement_id,
                    patient_id=mother["patient_id"],
                    pregnancy_id=mother["pregnancy_id"],
                    recorded_by="Synthetic replacement",
                    idempotency_key=uuid4(),
                    simulation_only=True,
                )
            )

            require(
                connection.scalar(
                    sa.select(deliveries.c.status)
                    .where(deliveries.c.id == replacement_id)
                ) == "draft",
                "Independent replacement delivery created",
            )

            require(
                connection.scalar(
                    sa.select(sa.func.count())
                    .select_from(links)
                    .where(links.c.delivery_id == replacement_id)
                ) == 0,
                "No automatic transfer to replacement delivery",
            )

            require(
                connection.scalar(
                    sa.select(sa.func.count())
                    .select_from(links)
                    .where(
                        links.c.delivery_id == mother["delivery_id"]
                    )
                ) == 3,
                "Original delivery retains postpartum history",
            )

            reject(
                "Reassign historical observation to replacement",
                links.update()
                .where(links.c.id == first["id"])
                .values(delivery_id=replacement_id),
                sqlstate="23514",
            )

            require(
                dict(connection.execute(
                    sa.select(links)
                    .where(links.c.id == first["id"])
                ).mappings().one()) == dict(original_link),
                "Historical linkage remains permanently unchanged",
            )

            show("\n========== FINAL INTEGRITY ==========")

            require(
                link_count() == 3,
                "Exactly three valid postpartum links retained",
            )

            require(
                connection.scalar(
                    sa.select(sa.func.count())
                    .select_from(
                        links.join(
                            panels,
                            links.c.panel_id == panels.c.id,
                        )
                    )
                    .where(
                        panels.c.subject_type != "maternal"
                    )
                ) == 0,
                "No fetal postpartum links",
            )

        finally:

            if transaction.is_active:
                transaction.rollback()

    with engine.connect() as connection:

        for table in (
            patients,
            pregnancies,
            fetuses,
            deliveries,
            outcomes,
            panels,
            readings,
            links,
        ):

            require(
                connection.scalar(
                    sa.select(sa.func.count()).select_from(table)
                ) == 0,
                "Synthetic fixture rollback: " + table.name,
            )

    require(
        engine.pool.checkedout() == 0,
        "All database connections returned",
    )

    show("\n============================================")
    show("POSTPARTUM DATABASE BEHAVIORAL TEST SUMMARY")
    show("Passed checks: " + str(len(passed)))
    show("Valid records: VERIFIED")
    show("Invalid records: REJECTED")
    show("Ownership: VERIFIED")
    show("Measurement safeguards: VERIFIED")
    show("Duplicate protection: VERIFIED")
    show("Fixture rollback: VERIFIED")
    show("ALL POSTPARTUM DATABASE CHECKS PASSED")
    show("============================================")

    return len(passed)