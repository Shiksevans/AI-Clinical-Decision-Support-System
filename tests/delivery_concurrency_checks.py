"""
WardLight delivery correction concurrency regression checks.

These checks require a fresh, isolated PostgreSQL cluster.
Only synthetic identities are generated.

The harness verifies PostgreSQL blocking, competing commits,
rollback recovery, twin identity preservation and audit history.

Foreign keys are omitted from this focused concurrency fixture.
Full migration integration requires separate verification.
"""

from pathlib import Path
import re


def run_delivery_concurrency(
    engine,
    *,
    data_directory,
    run_directory,
    show=print,
):
    """Run the isolated concurrency regression checks."""

    run_directory = Path(run_directory).resolve()
    data_directory = Path(data_directory).resolve()

    if engine.dialect.name != "postgresql":
        raise RuntimeError("PostgreSQL is required.")

    if not re.fullmatch(r"run_[0-9a-f]{32}", run_directory.name):
        raise RuntimeError("Unrecognized temporary cluster directory.")

    if data_directory != run_directory / "data":
        raise RuntimeError("Unexpected database directory.")

    if not (data_directory / "PG_VERSION").is_file():
        raise RuntimeError("PostgreSQL cluster marker missing.")

    if not (data_directory / "postmaster.pid").is_file():
        raise RuntimeError("Temporary PostgreSQL server is inactive.")

    import time
    from uuid import uuid4
    from queue import Queue
    from concurrent.futures import ThreadPoolExecutor

    import sqlalchemy as sa



    from app.models.patient import Patient
    from app.models.pregnancy import PregnancyEpisode
    from app.models.fetus import PregnancyFetus

    from app.models.delivery import (
        DeliveryEpisode,
        BirthOutcome,
        NewbornLink,
    )

    from app.models.delivery_guards import (
        guard_statements,
    )

    from app.models.delivery_relationship_guards import (
        relationship_guard_statements,
    )

    from app.services.delivery_corrections import (
        correct_delivery_records,
        DeliveryCorrectionError,
    )

    show("\n============================================")
    show("LIVE DELIVERY CONCURRENCY TESTING")
    show("============================================")

    results = []

    def require(condition, description):
        if not condition:
            show("FAIL | " + description)
            raise AssertionError(description)

        results.append(description)

        show(
            f"PASS | {len(results):02d} | {description}"
        )

    d = DeliveryEpisode.__table__
    o = BirthOutcome.__table__
    l = NewbornLink.__table__

    tables = [d, o, l]

    show("\n========== GROUP 1: ISOLATION ==========")

    with engine.connect() as connection:

        info = connection.execute(
            sa.text("""
                SELECT
                    current_user AS username,
                    current_setting('data_directory') AS directory,
                    inet_server_port() AS port,
                    inet_server_addr() AS address
            """)
        ).mappings().one()

        require(
            info["username"] == "wardlight_test_admin",
            "Independent PostgreSQL user",
        )

        require(
            Path(info["directory"]).resolve() == Path(data_directory).resolve(),
            "Independent database directory",
        )

        require(
            str(info["address"]) == "127.0.0.1",
            "Local PostgreSQL connection",
        )

        require(
            Path(data_directory).resolve().parent == Path(run_directory).resolve(),
            "Temporary run directory ownership",
        )

        require(
            Path(run_directory).name.startswith("run_"),
            "Temporary cluster identity",
        )

        existing = sa.inspect(connection).get_table_names(
            schema="public"
        )

        require(
            len(existing) == 0,
            "Testing database initially empty",
        )

    show("\n========== GROUP 2: TEST STRUCTURE ==========")

    with engine.begin() as connection:

        for table in tables:

            ddl = sa.schema.CreateTable(
                table,
                include_foreign_key_constraints=[],
            )

            connection.execute(ddl)

            for index in sorted(
                table.indexes,
                key=lambda item: item.name or "",
            ):
                connection.execute(
                    sa.schema.CreateIndex(index)
                )

            require(
                sa.inspect(connection).has_table(table.name),
                "Created isolated " + table.name,
            )

        for table in tables:

            statements = list(
                guard_statements(table.name, "public")
            )

            require(
                len(statements) > 0,
                "Lifecycle guard SQL available: " + table.name,
            )

            for statement in statements:
                connection.exec_driver_sql(statement)

        for table in tables:

            statements = list(
                relationship_guard_statements(
                    table.name,
                    "public",
                )
            )

            require(
                len(statements) > 0,
                "Relationship guard SQL available: " + table.name,
            )

            for statement in statements:
                connection.exec_driver_sql(statement)

        for table in tables:

            trigger_count = connection.scalar(
                sa.text("""
                    SELECT count(*)
                    FROM pg_trigger t
                    JOIN pg_class c
                        ON c.oid = t.tgrelid
                    JOIN pg_namespace n
                        ON n.oid = c.relnamespace
                    WHERE n.nspname = 'public'
                      AND c.relname = :name
                      AND NOT t.tgisinternal
                      AND t.tgenabled <> 'D'
                """),
                {"name": table.name},
            )

            require(
                trigger_count >= 2,
                "Database guards active: " + table.name,
            )

    show("\n========== GROUP 3: SYNTHETIC FIXTURES ==========")

    def create_fixture(label):

        fixture = {
            "mother": uuid4(),
            "pregnancy": uuid4(),
            "delivery": uuid4(),
            "outcomes": [uuid4(), uuid4()],
            "links": [uuid4(), uuid4()],
            "fetuses": [uuid4(), uuid4()],
            "newborns": [uuid4(), uuid4()],
        }

        with engine.begin() as connection:

            connection.execute(
                d.insert().values(
                    id=fixture["delivery"],
                    patient_id=fixture["mother"],
                    pregnancy_id=fixture["pregnancy"],
                    recorded_by="Synthetic test",
                    idempotency_key=uuid4(),
                    simulation_only=True,
                )
            )

            for i in range(2):

                connection.execute(
                    o.insert().values(
                        id=fixture["outcomes"][i],
                        patient_id=fixture["mother"],
                        pregnancy_id=fixture["pregnancy"],
                        delivery_id=fixture["delivery"],
                        fetus_id=fixture["fetuses"][i],
                        birth_order=i + 1,
                        recorded_by="Synthetic test",
                        idempotency_key=uuid4(),
                        simulation_only=True,
                    )
                )

                connection.execute(
                    l.insert().values(
                        id=fixture["links"][i],
                        maternal_patient_id=fixture["mother"],
                        birth_outcome_id=fixture["outcomes"][i],
                        newborn_patient_id=fixture["newborns"][i],
                        linked_by="Synthetic test",
                        idempotency_key=uuid4(),
                        simulation_only=True,
                    )
                )

        require(
            len(set(fixture["fetuses"])) == 2,
            label + " independent fetal identities",
        )

        require(
            len(set(fixture["newborns"])) == 2,
            label + " independent newborn identities",
        )

        return fixture

    commit_fixture = create_fixture("Commit scenario")
    rollback_fixture = create_fixture("Rollback scenario")

    def configure(connection):

        connection.exec_driver_sql(
            "SET LOCAL lock_timeout = '15s'"
        )

        connection.exec_driver_sql(
            "SET LOCAL statement_timeout = '25s'"
        )

    def correct(connection, fixture, reviewer):

        return correct_delivery_records(
            connection,
            patient_id=fixture["mother"],
            pregnancy_id=fixture["pregnancy"],
            delivery_id=fixture["delivery"],
            scope="delivery",
            corrected_by=reviewer,
            reason="Synthetic concurrency verification",
        )

    def competitor(fixture, pid_queue):

        try:

            with engine.begin() as connection:

                configure(connection)

                pid = connection.scalar(
                    sa.text("SELECT pg_backend_pid()")
                )

                pid_queue.put(pid)

                receipt = correct(
                    connection,
                    fixture,
                    "Reviewer B",
                )

            return ("success", receipt)

        except DeliveryCorrectionError as exc:

            return (
                "rejected",
                getattr(exc, "code", str(exc)),
            )

    def verify_history(fixture, reviewer, label):

        with engine.connect() as connection:

            delivery = connection.execute(
                sa.select(d).where(
                    d.c.id == fixture["delivery"]
                )
            ).mappings().one()

            outcomes = connection.execute(
                sa.select(o).where(
                    o.c.delivery_id == fixture["delivery"]
                )
            ).mappings().all()

            links = connection.execute(
                sa.select(l).where(
                    l.c.birth_outcome_id.in_(
                        fixture["outcomes"]
                    )
                )
            ).mappings().all()

        require(
            delivery["status"] == "entered_in_error",
            label + " delivery corrected",
        )

        require(
            len(outcomes) == 2,
            label + " both original outcomes retained",
        )

        require(
            len(links) == 2,
            label + " both original links retained",
        )

        require(
            {row["id"] for row in outcomes}
            == set(fixture["outcomes"]),
            label + " original outcome identities preserved",
        )

        require(
            {row["id"] for row in links}
            == set(fixture["links"]),
            label + " original link identities preserved",
        )

        require(
            {row["fetus_id"] for row in outcomes}
            == set(fixture["fetuses"]),
            label + " fetal identities preserved",
        )

        require(
            {
                (row["birth_outcome_id"], row["newborn_patient_id"])
                for row in links
            } == set(zip(
                fixture["outcomes"],
                fixture["newborns"],
            )),
            label + " newborn assignments preserved",
        )

        require(
            all(
                row["record_status"] == "entered_in_error"
                for row in outcomes
            ),
            label + " both outcomes corrected",
        )

        require(
            all(
                row["record_status"] == "entered_in_error"
                for row in links
            ),
            label + " both links corrected",
        )

        rows = [delivery, *outcomes, *links]

        require(
            all(
                row["entered_in_error_by"] == reviewer
                for row in rows
            ),
            label + " correct reviewer retained",
        )

        require(
            all(
                row["entered_in_error_reason"]
                == "Synthetic concurrency verification"
                for row in rows
            ),
            label + " correction reason preserved",
        )

        timestamps = {
            row["entered_in_error_at"]
            for row in rows
        }

        require(
            len(timestamps) == 1 and None not in timestamps,
            label + " shared correction timestamp",
        )

        require(
            all(row["simulation_only"] for row in rows),
            label + " simulation-only protection preserved",
        )

    def run_race(fixture, commit_first):

        label = "Commit" if commit_first else "Rollback"

        pid_queue = Queue()

        with ThreadPoolExecutor(max_workers=1) as pool:

            with engine.connect() as first:

                transaction = first.begin()

                try:

                    configure(first)

                    first_pid = first.scalar(
                        sa.text("SELECT pg_backend_pid()")
                    )

                    receipt = correct(
                        first,
                        fixture,
                        "Reviewer A",
                    )

                    require(
                        receipt.delivery_invalidated,
                        label + " first correction prepared",
                    )

                    require(
                        set(receipt.outcome_ids)
                        == set(fixture["outcomes"]),
                        label + " first correction includes twins",
                    )

                    require(
                        set(receipt.link_ids)
                        == set(fixture["links"]),
                        label + " first correction includes both links",
                    )

                    future = pool.submit(
                        competitor,
                        fixture,
                        pid_queue,
                    )

                    second_pid = pid_queue.get(timeout=10)

                    show(
                        f"Reviewer A PID: {first_pid}"
                    )

                    show(
                        f"Reviewer B PID: {second_pid}"
                    )

                    require(
                        first_pid != second_pid,
                        label + " separate PostgreSQL sessions",
                    )

                    deadline = time.monotonic() + 7
                    blocked = False

                    while time.monotonic() < deadline:

                        if future.done():
                            result = future.result()

                            raise AssertionError(
                                "Competing correction finished "
                                "before lock release: "
                                + str(result)
                            )

                        blocked = first.scalar(
                            sa.text("""
                                SELECT CAST(:holder AS integer)
                                = ANY(
                                    pg_blocking_pids(
                                        CAST(:worker AS integer)
                                    )
                                )
                            """),
                            {
                                "holder": first_pid,
                                "worker": second_pid,
                            },
                        )

                        if blocked:
                            break

                        time.sleep(0.05)

                    require(
                        blocked,
                        label + " PostgreSQL blocking confirmed",
                    )

                    require(
                        not future.done(),
                        label + " competing correction waits",
                    )

                    with engine.connect() as observer:

                        visible_status = observer.scalar(
                            sa.select(d.c.status).where(
                                d.c.id == fixture["delivery"]
                            )
                        )

                        require(
                            visible_status == "draft",
                            label + " uncommitted changes isolated",
                        )

                    if commit_first:
                        transaction.commit()
                        show("Reviewer A committed.")
                    else:
                        transaction.rollback()
                        show("Reviewer A rolled back.")

                    result, detail = future.result(timeout=30)

                    show("Reviewer B result: " + result)

                    if commit_first:

                        require(
                            result == "rejected",
                            "Duplicate correction rejected",
                        )

                        show(
                            "Rejection code: " + str(detail)
                        )

                        require(
                            detail == "delivery_already_invalidated",
                            "Expected duplicate correction reason",
                        )

                    else:

                        require(
                            result == "success",
                            "Competing correction succeeds after rollback",
                        )

                        require(
                            detail.delivery_invalidated,
                            "Reviewer B completed delivery correction",
                        )

                        require(
                            set(detail.outcome_ids)
                            == set(fixture["outcomes"]),
                            "Reviewer B corrected both outcomes",
                        )

                        require(
                            set(detail.link_ids)
                            == set(fixture["links"]),
                            "Reviewer B corrected both newborn links",
                        )

                finally:

                    if transaction.is_active:
                        transaction.rollback()

        verify_history(
            fixture,
            "Reviewer A" if commit_first else "Reviewer B",
            label,
        )

    show("\n========== GROUP 4: COMPETING COMMIT ==========")

    run_race(commit_fixture, True)

    show("\n========== GROUP 5: COMPETING ROLLBACK ==========")

    run_race(rollback_fixture, False)

    show("\n========== GROUP 6: FINAL INTEGRITY ==========")

    with engine.connect() as connection:

        for table, expected in [
            (d, 2),
            (o, 4),
            (l, 4),
        ]:

            count = connection.scalar(
                sa.select(sa.func.count()).select_from(table)
            )

            require(
                count == expected,
                f"{table.name} retained exactly {expected} records",
            )

        pending_locks = connection.scalar(
            sa.text("""
                SELECT count(*)
                FROM pg_locks
                WHERE NOT granted
                  AND database = (
                      SELECT oid
                      FROM pg_database
                      WHERE datname = current_database()
                  )
            """)
        )

        require(
            pending_locks == 0,
            "No pending database locks",
        )

    require(
        engine.pool.checkedout() == 0,
        "Zero checked-out PostgreSQL connections",
    )

    show("\n============================================")
    show("DELIVERY CONCURRENCY TEST SUMMARY")
    show("============================================")
    show("Passed checks: " + str(len(results)))
    show("Competing commit: PASSED")
    show("Competing rollback: PASSED")
    show("PostgreSQL blocking: VERIFIED")
    show("Twin identity preservation: VERIFIED")
    show("Correction history: VERIFIED")
    show("Connection cleanup: VERIFIED")
    show("ALL CONCURRENCY CHECKS PASSED")

    return len(results)
