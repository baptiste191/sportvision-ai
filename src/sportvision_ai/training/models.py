"""Shared input and output contracts for the training journal."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

type WorkoutKind = Literal["completed", "planned"]
type Sport = Literal["strength", "running", "tennis", "other"]
type Label = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]


class Entry(BaseModel):
    """One strength set or one timed or measured activity."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    exercise: Label
    reps: int | None = Field(default=None, ge=1, le=999)
    load_kg: float | None = Field(default=None, ge=0, le=2000)
    duration_seconds: int | None = Field(default=None, ge=1, le=86400)
    distance_m: int | None = Field(default=None, ge=1, le=500000)
    effort: int | None = Field(default=None, ge=1, le=10)

    @model_validator(mode="after")
    def check_measurement(self) -> "Entry":
        if (
            self.reps is None
            and self.duration_seconds is None
            and self.distance_m is None
        ):
            raise ValueError("Provide repetitions, a duration, or a distance.")
        if self.load_kg is not None and self.reps is None:
            raise ValueError("A load in kilograms requires repetitions.")
        return self


class WorkoutInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: WorkoutKind
    sport: Sport
    title: Label
    day: date
    notes: str = Field(default="", max_length=2000)
    entries: list[Entry] = Field(min_length=1, max_length=50)


class Workout(WorkoutInput):
    id: UUID
    source_plan_id: UUID | None = None


class WorkoutPage(BaseModel):
    items: list[Workout]
    next_offset: int | None
    completed_plan_ids: list[UUID] = Field(default_factory=list)


class ExerciseStats(BaseModel):
    name: str
    sessions: int = 0
    sets: int = 0
    reps: int = 0
    volume_kg: float | None = None
    duration_seconds: int = 0
    distance_m: int = 0


class PlanningContext(BaseModel):
    start: date
    end: date
    exercise: str | None
    session_count: int
    exercises: list[ExerciseStats]
    recent: list[Workout]
    upcoming: list[Workout]
    upcoming_truncated: bool
