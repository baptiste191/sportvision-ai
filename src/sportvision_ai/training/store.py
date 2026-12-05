"""Storage and filtering contracts shared by the API and its adapters."""

from dataclasses import dataclass
from datetime import date
from typing import Protocol
from uuid import UUID

from sportvision_ai.training.models import Sport, Workout, WorkoutInput, WorkoutKind


@dataclass(frozen=True)
class WorkoutFilter:
    kind: WorkoutKind | None = None
    start: date | None = None
    end: date | None = None
    ascending: bool = False
    sport: Sport | None = None


class StoreConflict(Exception):
    """A journal constraint prevents the requested write."""


class WorkoutStore(Protocol):
    def list_workouts(
        self, filters: WorkoutFilter, *, limit: int, offset: int
    ) -> list[Workout]: ...
    def get(self, workout_id: UUID) -> Workout | None: ...
    def create(
        self, data: WorkoutInput, source_plan_id: UUID | None = None
    ) -> Workout: ...
    def replace(self, workout_id: UUID, data: WorkoutInput) -> Workout | None: ...
    def delete(self, workout_id: UUID) -> bool: ...
    def completed_plans(self, ids: list[UUID]) -> set[UUID]: ...
