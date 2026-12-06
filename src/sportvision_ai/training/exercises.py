"""Canonical strength exercises and their video-analysis readiness."""

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

type AnalysisStatus = Literal["available", "next", "later"]
type Measurement = Literal["reps", "duration"]
type ExerciseKind = Literal["strength", "mobility", "stretch", "balance"]


@dataclass(frozen=True)
class Exercise:
    id: str
    name: str
    group: str
    analysis: AnalysisStatus
    view: str
    signal: str
    measurement: Measurement = "reps"
    aliases: tuple[str, ...] = ()
    kind: ExerciseKind = "strength"
    muscles: tuple[str, ...] = ()
    equipment: str = "Sans matériel"
    goals: tuple[str, ...] = ()
    cue: str = ""


def _load_catalog() -> tuple[Exercise, ...]:
    path = Path(__file__).with_name("exercise_catalog.json")
    return tuple(
        Exercise(
            **{
                **record,
                "aliases": tuple(record.get("aliases", ())),
                "muscles": tuple(record["muscles"]),
                "goals": tuple(record.get("goals", ())),
            }
        )
        for record in json.loads(path.read_text(encoding="utf-8"))
    )


EXERCISES = _load_catalog()


def normalize_label(value: str) -> str:
    """Match legacy names, slugs, case, and typography without guessing an exercise."""
    without_accents = "".join(
        character
        for character in unicodedata.normalize("NFKD", value)
        if not unicodedata.category(character).startswith("M")
    )
    return re.sub(r"[^a-z0-9]+", " ", without_accents.casefold()).strip()


_EXERCISE_INDEX = {
    normalize_label(value): exercise
    for exercise in EXERCISES
    for value in (exercise.id, exercise.name, *exercise.aliases)
}


def find_exercise(value: str) -> Exercise | None:
    return _EXERCISE_INDEX.get(normalize_label(value))


def canonical_name(value: str) -> str:
    exercise = find_exercise(value)
    return exercise.name if exercise else value


def filter_exercises(
    *,
    search: str | None = None,
    kind: ExerciseKind | None = None,
    muscle: str | None = None,
    primary_only: bool = False,
    equipment: str | None = None,
    goal: str | None = None,
) -> tuple[Exercise, ...]:
    terms = normalize_label(search or "").split()
    muscle_key = normalize_label(muscle) if muscle else None
    equipment_key = normalize_label(equipment) if equipment else None

    def matches(item: Exercise) -> bool:
        description = normalize_label(
            " ".join(
                (
                    item.name,
                    item.id,
                    *item.aliases,
                    *item.muscles,
                    item.equipment,
                    item.group,
                )
            )
        )
        return (
            (kind is None or item.kind == kind)
            and (
                muscle_key is None
                or muscle_key
                in map(
                    normalize_label, item.muscles[:1] if primary_only else item.muscles
                )
            )
            and (
                equipment_key is None
                or equipment_key == normalize_label(item.equipment)
            )
            and (goal is None or goal in item.goals)
            and all(term in description for term in terms)
        )

    return tuple(item for item in EXERCISES if matches(item))
