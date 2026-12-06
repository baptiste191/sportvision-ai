import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sportvision_ai.training import cli
from sportvision_ai.training.models import WorkoutInput
from sportvision_ai.training.sqlite_store import SQLiteStore
from sportvision_ai.training.supabase_store import SupabaseConfig
from sportvision_ai.web.app import create_app

HEADERS = {"X-SportVision-Client": "journal"}
ROOT = "/api/v1"


@pytest.fixture
def journal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setenv("SPORTVISION_DB", str(tmp_path / "training.sqlite3"))
    with TestClient(
        create_app(), base_url="http://localhost", headers=HEADERS
    ) as client:
        yield client


def workout(kind="completed", title="Jambes", day="2026-12-05", **fields):
    return {
        "kind": kind,
        "sport": "strength",
        "title": title,
        "day": day,
        "notes": "",
        "entries": [{"exercise": "Squat", "reps": 5, "load_kg": 20, "effort": 7}],
        **fields,
    }


def create(journal: TestClient, payload: dict) -> dict:
    response = journal.post(f"{ROOT}/workouts", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_completed_workout_and_plan_remain_separate(journal: TestClient) -> None:
    plan = create(journal, workout("planned"))
    url = f"{ROOT}/workouts/{plan['id']}"
    session = workout(
        day="2026-12-06", entries=[{"exercise": "Squat", "reps": 4, "load_kg": 20}]
    )
    response = journal.post(f"{url}/complete", json=session)
    assert response.status_code == 201, response.text
    completed = response.json()
    assert completed["source_plan_id"] == plan["id"]
    assert journal.get(url).json() == plan
    assert journal.post(f"{url}/complete", json=session).status_code == 409
    assert journal.delete(url).status_code == 409
    planned = journal.get(f"{ROOT}/workouts", params={"kind": "planned"}).json()
    assert planned["completed_plan_ids"] == [plan["id"]]
    report = journal.get(
        f"{ROOT}/planning/context", params={"today": "2026-12-06"}
    ).json()
    assert report["session_count"] == 1
    assert report["exercises"][0]["volume_kg"] == 80
    assert report["upcoming"] == []


def test_filters_paginates_and_edits_without_mixing_plans_into_stats(
    journal: TestClient,
) -> None:
    create(journal, workout("planned", day="2026-12-09"))
    older = create(journal, workout(day="2026-12-02"))
    newer = create(journal, workout(day="2026-12-04"))
    legacy = SQLiteStore(Path(journal.app.state.training_db)).create(
        WorkoutInput.model_validate(
            workout(
                title="Footing",
                sport="running",
                entries=[
                    {
                        "exercise": "Footing",
                        "duration_seconds": 1800,
                        "distance_m": 5000,
                    }
                ],
            )
        ),
    )
    results = journal.get(
        f"{ROOT}/workouts",
        params={"kind": "completed", "sport": "strength", "limit": 1},
    )
    assert results.json()["items"][0]["id"] == newer["id"]
    assert results.json()["next_offset"] == 1
    url = f"{ROOT}/workouts/{older['id']}"
    assert journal.put(url, json=workout("planned")).status_code == 409
    assert (
        journal.put(url, json=workout(title="Bas du corps")).json()["title"]
        == "Bas du corps"
    )
    assert journal.get(f"{ROOT}/workouts/{legacy.id}").json()["sport"] == "running"
    assert all(
        item["sport"] == "strength"
        for item in journal.get(f"{ROOT}/workouts").json()["items"]
    )
    context = journal.get(
        f"{ROOT}/planning/context",
        params={
            "exercise": "squat",
            "today": "2026-12-06",
            "start": "2026-12-01",
        },
    ).json()
    assert len(context["recent"]) == 2
    assert context["exercises"][0]["reps"] == 10
    assert context["upcoming"][0]["kind"] == "planned"
    assert context["session_count"] == 2


def test_catalog_sets_names_and_measurements_for_new_muscle_training(
    journal: TestClient,
) -> None:
    catalog = journal.get(f"{ROOT}/exercises").json()
    assert len({item["id"] for item in catalog}) == len(catalog)
    assert [item["id"] for item in catalog if item["analysis"] == "available"] == [
        "bodyweight-squat"
    ]
    plan = create(
        journal,
        workout(
            "planned",
            entries=[
                {"exercise": "curl biceps", "reps": 8, "load_kg": 10},
                {"exercise": "front-plank", "duration_seconds": 30},
            ],
        ),
    )
    assert [entry["exercise"] for entry in plan["entries"]] == [
        "Curl biceps avec haltères",
        "Gainage ventral sur les avant-bras",
    ]
    for data in (
        workout(sport="running"),
        workout("planned", entries=[{"exercise": "Mouvement libre", "reps": 5}]),
        workout("planned", entries=[{"exercise": "front-plank", "reps": 5}]),
    ):
        assert journal.post(f"{ROOT}/workouts", json=data).status_code == 422


def test_context_groups_old_squat_aliases_with_new_canonical_name(
    journal: TestClient,
) -> None:
    SQLiteStore(Path(journal.app.state.training_db)).create(
        WorkoutInput.model_validate(workout())
    )
    create(journal, workout(entries=[{"exercise": "bodyweight-squat", "reps": 5}]))
    result = journal.get(
        f"{ROOT}/planning/context",
        params={
            "exercise": "bodyweight-squat",
            "today": "2026-12-05",
        },
    ).json()
    assert result["exercises"][0]["name"] == "Squat au poids du corps"
    assert result["exercises"][0]["sessions"] == 2


def test_rejects_bad_workouts_and_unmarked_mutations(journal: TestClient) -> None:
    assert (
        journal.post(
            f"{ROOT}/workouts", json=workout(entries=[{"exercise": "Squat"}])
        ).status_code
        == 422
    )
    assert (
        journal.post(
            f"{ROOT}/workouts", json=workout(user_id="not-allowed")
        ).status_code
        == 422
    )
    assert (
        journal.post(
            f"{ROOT}/workouts",
            json=workout(),
            headers={"X-SportVision-Client": "other"},
        ).status_code
        == 403
    )
    assert (
        journal.get(
            f"{ROOT}/planning/context",
            params={"start": "2024-01-01", "end": "2026-01-01"},
        ).status_code
        == 422
    )


def test_supabase_adapter_only_uses_user_jwt(
    journal: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    journal.app.state.supabase = SupabaseConfig(
        "https://example.test", "sb_publishable_fake"
    )
    assert journal.get(f"{ROOT}/workouts").status_code == 401
    calls = []

    def request(self, method, path, **kwargs):
        calls.append((method, path, kwargs))
        return []

    monkeypatch.setattr(SupabaseConfig, "request", request)
    response = journal.get(
        f"{ROOT}/workouts", headers={"Authorization": "Bearer user.scoped.token"}
    )
    assert response.status_code == 200
    assert calls[0][2]["token"] == "user.scoped.token"
    assert calls[0][0:2] == ("GET", "/rest/v1/workouts")


def test_cli_context_returns_compact_json(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        "sys.argv", ["sportvision-train", "context", "--exercise", "Squat"]
    )
    monkeypatch.setattr(cli, "access_token", lambda _: None)
    calls = []

    def request(base, method, path, **kwargs):
        calls.append((method, path, kwargs["query"]["exercise"]))
        return {"session_count": 1, "recent": []}

    monkeypatch.setattr(cli, "request", request)
    cli.main()
    output = capsys.readouterr().out
    assert (
        output
        == json.dumps({"session_count": 1, "recent": []}, separators=(",", ":")) + "\n"
    )
    assert calls == [("GET", "/planning/context", "Squat")]


def test_library_supports_runner_mobility_and_stock_catalog_filters(journal):
    url = f"{ROOT}/exercises"
    entries = journal.get(url).json()
    assert len(entries) >= 100
    assert len({item["name"] for item in entries}) == len(entries)
    assert all(item["muscles"] and item["equipment"] for item in entries)

    stretches = journal.get(
        url, params={"goal": "runner-foot", "kind": "stretch", "muscle": "mollets"}
    ).json()
    assert {item["id"] for item in stretches} == {
        "straight-knee-calf-stretch",
        "bent-knee-calf-stretch",
    }

    session = create(
        journal,
        workout(
            "planned",
            entries=[
                {"exercise": "short-foot", "reps": 8},
                {"exercise": "knee-to-wall", "reps": 6},
                {"exercise": "bent-knee-calf-stretch", "duration_seconds": 25},
            ],
        ),
    )
    assert session["entries"][2]["duration_seconds"] == 25
    assert session["entries"][2]["exercise"] == "Étirement du mollet genou fléchi"
