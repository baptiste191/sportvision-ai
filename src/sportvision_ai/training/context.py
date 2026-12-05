"""Build bounded, deterministic planning context from confirmed workouts."""

from collections.abc import Iterator
from datetime import date
from itertools import batched

from sportvision_ai.training.models import ExerciseStats, PlanningContext, Workout
from sportvision_ai.training.store import WorkoutFilter, WorkoutStore

PAGE_SIZE = 100


def history(store: WorkoutStore, filters: WorkoutFilter) -> Iterator[Workout]:
    offset = 0
    while True:
        page = store.list_workouts(filters, limit=PAGE_SIZE, offset=offset)
        yield from page
        if len(page) < PAGE_SIZE:
            return
        offset += len(page)


def build_context(
    store: WorkoutStore,
    start: date,
    end: date,
    today: date,
    exercise: str | None,
) -> PlanningContext:
    key = exercise.strip().casefold() if exercise else None
    summaries: dict[str, ExerciseStats] = {}
    recent = []
    session_count = 0
    for workout in history(store, WorkoutFilter("completed", start, end)):
        entries = [
            entry
            for entry in workout.entries
            if not key or entry.exercise.casefold() == key
        ]
        if entries:
            session_count += 1
            if len(recent) < 5:
                recent.append(workout.model_copy(update={"entries": entries}))
        seen = set()
        for entry in entries:
            label = entry.exercise.casefold()
            stats = summaries.setdefault(label, ExerciseStats(name=entry.exercise))
            if label not in seen:
                stats.sessions += 1
                seen.add(label)
            if entry.reps is not None:
                stats.sets += 1
                stats.reps += entry.reps
            if entry.load_kg is not None and entry.reps is not None:
                stats.volume_kg = (stats.volume_kg or 0) + entry.load_kg * entry.reps
            stats.duration_seconds += entry.duration_seconds or 0
            stats.distance_m += entry.distance_m or 0

    upcoming = []
    for batch in batched(
        history(store, WorkoutFilter("planned", today, ascending=True)), PAGE_SIZE
    ):
        completed = store.completed_plans([plan.id for plan in batch])
        candidates = [
            plan
            for plan in batch
            if plan.id not in completed
            and (
                not key
                or any(entry.exercise.casefold() == key for entry in plan.entries)
            )
        ]
        upcoming.extend(candidates[: 6 - len(upcoming)])
        if len(upcoming) == 6:
            break

    for stats in summaries.values():
        if stats.volume_kg is not None:
            stats.volume_kg = round(stats.volume_kg, 2)
    return PlanningContext(
        start=start,
        end=end,
        exercise=exercise,
        session_count=session_count,
        exercises=sorted(summaries.values(), key=lambda s: s.name.casefold()),
        recent=recent,
        upcoming=upcoming[:5],
        upcoming_truncated=len(upcoming) > 5,
    )
