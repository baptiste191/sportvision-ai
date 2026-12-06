"""Versioned workout API shared by the browser and the agent CLI."""

from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from sportvision_ai.training.context import build_context
from sportvision_ai.training.exercises import Exercise, ExerciseKind, filter_exercises
from sportvision_ai.training.models import (
    PlanningContext,
    Sport,
    StrengthWorkoutInput,
    Workout,
    WorkoutKind,
    WorkoutPage,
)
from sportvision_ai.training.sqlite_store import SQLiteStore
from sportvision_ai.training.store import StoreConflict, WorkoutFilter, WorkoutStore
from sportvision_ai.training.supabase_store import SupabaseConfig, SupabaseStore

router = APIRouter(prefix="/api/v1", tags=["training"])
bearer = HTTPBearer(auto_error=False)


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr


def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


def client_header(x_sportvision_client: Annotated[str | None, Header()] = None) -> None:
    if x_sportvision_client not in {"journal", "cli"}:
        raise HTTPException(403, "Utilise le carnet SportVision AI ou sa CLI.")


def store_for_request(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> WorkoutStore:
    config: SupabaseConfig | None = request.app.state.supabase
    if config is None:
        return SQLiteStore(Path(request.app.state.training_db))
    if credentials is None or credentials.credentials.count(".") != 2:
        raise HTTPException(401, "Connecte-toi pour accéder à ton carnet.")
    return SupabaseStore(config, credentials.credentials)


Store = Annotated[WorkoutStore, Depends(store_for_request)]
private = Depends(private_response)
write = Depends(client_header)


@router.get("/exercises")
def exercise_catalog(
    search: Annotated[str | None, Query(max_length=100)] = None,
    kind: ExerciseKind | None = None,
    muscle: Annotated[str | None, Query(max_length=80)] = None,
    primary_only: bool = False,
    equipment: Annotated[str | None, Query(max_length=80)] = None,
    goal: Annotated[str | None, Query(max_length=40)] = None,
) -> tuple[Exercise, ...]:
    return filter_exercises(
        search=search,
        kind=kind,
        muscle=muscle,
        primary_only=primary_only,
        equipment=equipment,
        goal=goal,
    )


@router.get("/training/storage", dependencies=[private])
def training_storage(request: Request) -> dict[str, Literal["local", "supabase"]]:
    return {"mode": "supabase" if request.app.state.supabase else "local"}


@router.post("/training/login", dependencies=[private, write])
def login(request: Request, credentials: Login) -> dict[str, str]:
    config: SupabaseConfig | None = request.app.state.supabase
    if config is None:
        raise HTTPException(404, "Le carnet local ne requiert pas de connexion.")
    return {
        "access_token": config.sign_in(
            credentials.email, credentials.password.get_secret_value()
        )
    }


@router.get("/workouts", dependencies=[private])
def list_workouts(
    store: Store,
    kind: WorkoutKind | None = None,
    sport: Sport = "strength",
    start: date | None = None,
    end: date | None = None,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> WorkoutPage:
    if start and end and start > end:
        raise HTTPException(422, "La date de début doit précéder la date de fin.")
    items = store.list_workouts(
        WorkoutFilter(kind, start, end, ascending=kind == "planned", sport=sport),
        limit=limit + 1,
        offset=offset,
    )
    completed_plans = store.completed_plans(
        [item.id for item in items[:limit] if item.kind == "planned"]
    )
    return WorkoutPage(
        items=items[:limit],
        completed_plan_ids=sorted(completed_plans),
        next_offset=offset + limit if len(items) > limit else None,
    )


@router.post("/workouts", status_code=201, dependencies=[private, write])
def create_workout(data: StrengthWorkoutInput, store: Store) -> Workout:
    return store.create(data)


@router.get("/workouts/{workout_id}", dependencies=[private])
def get_workout(workout_id: UUID, store: Store) -> Workout:
    result = store.get(workout_id)
    if result is None:
        raise HTTPException(404, "Séance introuvable.")
    return result


@router.put("/workouts/{workout_id}", dependencies=[private, write])
def replace_workout(
    workout_id: UUID, data: StrengthWorkoutInput, store: Store
) -> Workout:
    current = get_workout(workout_id, store)
    if current.sport != "strength":
        raise HTTPException(
            409, "Cette séance historique utilise une autre discipline."
        )
    if current.kind != data.kind:
        raise HTTPException(
            409, "Pour réaliser une séance prévue, utilise la commande de réalisation."
        )
    result = store.replace(workout_id, data)
    if result is None:
        raise HTTPException(404, "Séance introuvable.")
    return result


@router.post(
    "/workouts/{workout_id}/complete", status_code=201, dependencies=[private, write]
)
def complete_workout(
    workout_id: UUID, data: StrengthWorkoutInput, store: Store
) -> Workout:
    plan = get_workout(workout_id, store)
    if plan.sport != "strength" or plan.kind != "planned" or data.kind != "completed":
        raise HTTPException(409, "Une réalisation doit partir d’une séance prévue.")
    try:
        return store.create(data, source_plan_id=plan.id)
    except StoreConflict as error:
        raise HTTPException(
            409, "Ce plan est déjà associé à une séance réalisée ou a été supprimé."
        ) from error


@router.delete("/workouts/{workout_id}", status_code=204, dependencies=[private, write])
def delete_workout(workout_id: UUID, store: Store) -> Response:
    try:
        deleted = store.delete(workout_id)
    except StoreConflict as error:
        raise HTTPException(409, "Cette séance est liée à une réalisation.") from error
    if not deleted:
        raise HTTPException(404, "Séance introuvable.")
    return Response(status_code=204)


@router.get("/planning/context", dependencies=[private])
def planning_context(
    store: Store,
    start: date | None = None,
    end: date | None = None,
    exercise: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    today: date | None = None,
) -> PlanningContext:
    current_day = today or date.today()
    end = end or current_day
    start = start or end - timedelta(days=27)
    if not 0 <= (end - start).days <= 365:
        raise HTTPException(422, "Choisis une période d’au plus 366 jours.")
    return build_context(store, start, end, current_day, exercise)
