"""Live postpartum service, API and concurrent submission checks."""

import ast
import threading

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.patient import Patient
from app.models.pregnancy import PregnancyEpisode
from app.models.fetus import PregnancyFetus
from app.models.delivery import DeliveryEpisode, BirthOutcome
from app.models.postpartum import PostpartumLink
from app.models.maternity_observation import (
    MaternityPanel,
    MaternityReading,
)

from app.routers.postpartum import router
from app.services.delivery_corrections import correct_delivery_records


def run_postpartum_integration(engine, data_directory):

    expected = Path(data_directory).resolve()

    if (
        engine.url.host != "127.0.0.1"
        or engine.url.database != "wardlight_postpartum_test"
        or not expected.parent.name.startswith("wardlight_postpartum_")
    ):
        raise RuntimeError("Independent PostgreSQL cluster required.")

    with engine.connect() as connection:

        actual = connection.execute(
            sa.text(
                "SELECT current_setting('data_directory'), "
                "inet_server_port(), current_database()"
            )
        ).one()

        if (
            Path(actual[0]).resolve() != expected
            or actual[1] != engine.url.port
            or actual[2] != engine.url.database
        ):
            raise RuntimeError("Isolated cluster identity mismatch.")

        if connection.scalar(
            sa.text("SELECT version_num FROM alembic_version")
        ) != "pp228124d803":
            raise RuntimeError("Incorrect migration revision.")

    passed = []

    def check(condition, label):

        if not condition:
            raise AssertionError(label)

        passed.append(label)
        print(f"PASS | {len(passed):03d} | {label}")

    patients = Patient.__table__
    pregnancies = PregnancyEpisode.__table__
    fetuses = PregnancyFetus.__table__
    deliveries = DeliveryEpisode.__table__
    outcomes = BirthOutcome.__table__
    panels = MaternityPanel.__table__
    readings = MaternityReading.__table__
    links = PostpartumLink.__table__

    now = datetime.now(timezone.utc)
    completed_at = now - timedelta(hours=2)
    started_at = completed_at - timedelta(hours=1)

    # Reuse the previously verified synthetic fixture function.
    fixture_path = Path("tests/postpartum_database_checks.py")

    tree = ast.parse(
        fixture_path.read_text(encoding="utf-8-sig")
    )

    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == "fixture"
    ]

    if len(matches) != 1:
        raise RuntimeError("Expected one verified fixture function.")

    fixture_module = ast.Module(
        body=[matches[0]],
        type_ignores=[],
    )

    ast.fix_missing_locations(fixture_module)

    with engine.begin() as connection:

        for table in (
            patients,
            deliveries,
            panels,
            readings,
            links,
        ):
            check(
                connection.scalar(
                    sa.select(sa.func.count()).select_from(table)
                ) == 0,
                "Initially empty " + table.name,
            )

        namespace = dict(globals())
        namespace.update(locals())

        exec(
            compile(
                fixture_module,
                str(fixture_path),
                "exec",
            ),
            namespace,
        )

        fixture = namespace["fixture"]

        mother = fixture()
        other = fixture()
        draft = fixture("draft")

    check(True, "Synthetic delivery fixtures committed")

    app = FastAPI()

    app.include_router(
        router,
        prefix="/patients/{patient_id}/pregnancies",
    )

    def isolated_session():

        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = isolated_session

    def url(owner):

        return (
            f"/patients/{owner['patient_id']}"
            f"/pregnancies/{owner['pregnancy_id']}"
            f"/deliveries/{owner['delivery_id']}"
            "/postpartum/observations"
        )

    def payload(value=82, minutes=15):

        return {
            "subject_type": "maternal",
            "observed_at": (
                completed_at + timedelta(minutes=minutes)
            ).isoformat(),
            "recorded_by": "Synthetic postpartum test",
            "setting": "Postpartum simulation",
            "simulation_only": True,
            "readings": [
                {
                    "code": "maternal_pulse",
                    "revision": 1,
                    "unit": "/min",
                    "number_value": value,
                }
            ],
        }

    def post(client, owner, body, key):

        return client.post(
            url(owner),
            json=body,
            headers={"Idempotency-Key": str(key)},
        )

    def expect(response, status, label):

        if response.status_code != status:
            raise AssertionError(
                f"{label}: expected {status}, "
                f"received {response.status_code}: "
                f"{response.text[:1000]}"
            )

        check(True, label)

    def counts():

        with engine.connect() as connection:

            return tuple(
                connection.scalar(
                    sa.select(sa.func.count()).select_from(table)
                )
                for table in (panels, readings, links)
            )

    print("\n========== RECORDING AND HISTORY APIs ==========")

    with TestClient(app) as client:

        initial = client.get(url(mother))

        expect(initial, 200, "Empty postpartum history available")

        check(
            initial.json()["total"] == 0,
            "Initial history empty",
        )

        request_id = uuid4()
        body = payload()

        result = post(client, mother, body, request_id)

        expect(result, 201, "Postpartum recording accepted")

        check(
            result.json()["panel_id"] == str(request_id),
            "Request UUID preserved as panel identity",
        )

        check(
            result.json()["created"] is True,
            "New recording marked created",
        )

        check(
            result.headers.get("Cache-Control") == "no-store",
            "Recording response disables caching",
        )

        check(
            counts() == (1, 1, 1),
            "Panel, reading and delivery link saved atomically",
        )

        retry = post(client, mother, body, request_id)

        expect(retry, 200, "Identical retry accepted")

        check(
            retry.json()["created"] is False,
            "Retry correctly marked as existing",
        )

        check(
            counts() == (1, 1, 1),
            "Identical retry creates no duplicate",
        )

        conflict = post(
            client,
            mother,
            payload(95),
            request_id,
        )

        expect(conflict, 409, "Changed retry rejected")

        check(
            counts() == (1, 1, 1),
            "Conflicting retry leaves storage unchanged",
        )

        full = payload(84, 30)

        for code in (
            "lochia",
            "uterine_tone",
            "vaginal_bleeding",
        ):
            full["readings"].append({
                "code": code,
                "revision": 1,
                "unit": "-",
                "text_value": "Synthetic documentation",
            })

        expect(
            post(client, mother, full, uuid4()),
            201,
            "All four postpartum measurements accepted",
        )

        check(
            counts() == (2, 5, 2),
            "All four readings persisted",
        )

        baseline = counts()

        invalid = payload()
        invalid["readings"][0]["unit"] = "kg"

        expect(
            post(client, mother, invalid, uuid4()),
            422,
            "Incorrect measurement unit rejected",
        )

        invalid = payload()

        invalid["readings"] = [{
            "code": "cervical_effacement",
            "revision": 1,
            "unit": "%",
            "number_value": 50,
        }]

        expect(
            post(client, mother, invalid, uuid4()),
            422,
            "Non-postpartum measurement rejected",
        )

        expect(
            post(client, mother, payload(minutes=-1), uuid4()),
            422,
            "Pre-completion timestamp rejected",
        )

        expect(
            post(client, mother, payload(minutes=500), uuid4()),
            422,
            "Future timestamp rejected",
        )

        expect(
            post(client, draft, body, uuid4()),
            409,
            "Draft delivery rejected",
        )

        invalid = payload()
        invalid["simulation_only"] = False

        expect(
            post(client, mother, invalid, uuid4()),
            422,
            "Non-simulation request rejected",
        )

        invalid = payload()
        invalid["subject_type"] = "fetal"
        invalid["fetus_id"] = str(mother["fetus_id"])

        expect(
            post(client, mother, invalid, uuid4()),
            422,
            "Fetal subject rejected",
        )

        expect(
            client.post(url(mother), json=body),
            422,
            "Missing idempotency key rejected",
        )

        wrong = dict(mother)
        wrong["delivery_id"] = other["delivery_id"]

        expect(
            post(client, wrong, body, uuid4()),
            404,
            "Cross-patient delivery rejected",
        )

        check(
            counts() == baseline,
            "Invalid API submissions leave no partial records",
        )

        history = client.get(url(mother))

        expect(history, 200, "Postpartum history retrieved")

        history_data = history.json()

        check(
            history_data["total"] == 2,
            "Correct history total",
        )

        check(
            len(history_data["items"][0]["readings"]) == 4,
            "Latest observation contains four measurements",
        )

        check(
            history_data["historical_only"] is False,
            "Completed delivery history marked current",
        )

        check(
            history.headers.get("Cache-Control") == "no-store",
            "History response disables caching",
        )

        page_one = client.get(
            url(mother),
            params={"page": 1, "limit": 1},
        ).json()

        page_two = client.get(
            url(mother),
            params={"page": 2, "limit": 1},
        ).json()

        check(
            page_one["total"] == 2
            and len(page_one["items"]) == 1,
            "History pagination total preserved",
        )

        check(
            page_one["items"][0]["panel_id"]
            != page_two["items"][0]["panel_id"],
            "History pages contain distinct observations",
        )

        filtered = client.get(
            url(mother),
            params={
                "start_at": (
                    completed_at + timedelta(minutes=20)
                ).isoformat(),
            },
        )

        expect(filtered, 200, "Timestamp filtering accepted")

        check(
            filtered.json()["total"] == 1,
            "Timestamp filtering returns correct observations",
        )

        expect(
            client.get(
                url(mother),
                params={
                    "start_at": now.isoformat(),
                    "end_at": completed_at.isoformat(),
                },
            ),
            422,
            "Reversed history date range rejected",
        )

        check(
            client.get(url(other)).json()["total"] == 0,
            "Other patient's history remains independent",
        )

        expect(
            client.get(url(wrong)),
            404,
            "Cross-patient history rejected",
        )

    print("\n========== CONCURRENT SUBMISSION TESTS ==========")

    def race(first_body, second_body):

        key = uuid4()
        barrier = threading.Barrier(2)

        def worker(data):

            with TestClient(app) as client:

                barrier.wait(timeout=15)

                response = post(
                    client,
                    mother,
                    data,
                    key,
                )

                return response.status_code, response.text

        with ThreadPoolExecutor(max_workers=2) as pool:

            futures = [
                pool.submit(worker, first_body),
                pool.submit(worker, second_body),
            ]

            result = [
                future.result(timeout=45)
                for future in futures
            ]

        print("Concurrent statuses:", [r[0] for r in result])

        return sorted(r[0] for r in result)

    before = counts()

    check(
        race(payload(86, 45), payload(86, 45)) == [200, 201],
        "Concurrent identical submissions create one record",
    )

    check(
        counts() == tuple(value + 1 for value in before),
        "Concurrent identical submission has one stored panel",
    )

    before = counts()

    check(
        race(payload(88, 60), payload(89, 60)) == [201, 409],
        "Concurrent conflicting submissions reject one request",
    )

    check(
        counts() == tuple(value + 1 for value in before),
        "Concurrent conflicting submission has one stored panel",
    )

    print("\n========== CORRECTED DELIVERY HISTORY ==========")

    with engine.begin() as connection:

        correction = correct_delivery_records(
            connection,
            patient_id=mother["patient_id"],
            pregnancy_id=mother["pregnancy_id"],
            delivery_id=mother["delivery_id"],
            scope="delivery",
            corrected_by="Synthetic integration reviewer",
            reason="Postpartum correction integration test",
        )

        check(
            correction.delivery_invalidated,
            "Delivery correction committed",
        )

    before = counts()

    with TestClient(app) as client:

        historical = client.get(url(mother))

        expect(
            historical,
            200,
            "Invalidated delivery history remains accessible",
        )

        history = historical.json()

        check(
            history["historical_only"] is True,
            "Invalidated history explicitly marked historical",
        )

        check(
            history["delivery_status"] == "entered_in_error",
            "Delivery correction status exposed",
        )

        check(
            history["total"] == 4,
            "All four observation panels retained after correction",
        )

        expect(
            post(client, mother, payload(90), uuid4()),
            409,
            "New recording against invalidated delivery rejected",
        )

        check(
            counts() == before,
            "Invalidated delivery recording leaves history unchanged",
        )

    check(
        engine.pool.checkedout() == 0,
        "All PostgreSQL connections returned",
    )

    print("\n============================================")
    print("POSTPARTUM INTEGRATION TEST SUMMARY")
    print("Passed checks:", len(passed))
    print("Recording API: PASSED")
    print("History API: PASSED")
    print("Pagination: PASSED")
    print("Date filtering: PASSED")
    print("Duplicate protection: PASSED")
    print("Concurrent identical submissions: PASSED")
    print("Concurrent conflicting submissions: PASSED")
    print("Correction history: PASSED")
    print("============================================")

    return len(passed)
