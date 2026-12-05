"""Canonical strength exercises and their video-analysis readiness."""

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

type AnalysisStatus = Literal["available", "next", "later"]
type Measurement = Literal["reps", "duration"]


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


EXERCISES = (
    Exercise(
        "bodyweight-squat",
        "Squat au poids du corps",
        "Jambes",
        "available",
        "Profil",
        "Répétitions, point bas et tempo",
        aliases=("Squat",),
    ),
    Exercise(
        "reverse-lunge",
        "Fente arrière",
        "Jambes",
        "next",
        "Profil, même côté sur toute la série",
        "Flexion du genou avant et retour debout",
    ),
    Exercise(
        "split-squat",
        "Fente statique",
        "Jambes",
        "next",
        "Profil",
        "Descente et remontée du bassin",
        aliases=("Split squat",),
    ),
    Exercise(
        "standing-calf-raise",
        "Extension des mollets debout",
        "Jambes",
        "next",
        "Profil, pieds dans le cadre",
        "Montée et descente du talon",
    ),
    Exercise(
        "glute-bridge",
        "Pont fessier",
        "Jambes",
        "next",
        "Profil, au niveau du sol",
        "Montée et descente du bassin",
        aliases=("Glute bridge",),
    ),
    Exercise(
        "goblet-squat",
        "Goblet squat",
        "Jambes",
        "later",
        "Profil",
        "Valider la pose avec la charge devant le buste",
    ),
    Exercise(
        "back-squat",
        "Squat arrière à la barre",
        "Jambes",
        "later",
        "Profil",
        "Valider le suivi malgré la barre et les disques",
        aliases=("Back squat",),
    ),
    Exercise(
        "front-squat",
        "Squat avant à la barre",
        "Jambes",
        "later",
        "Profil",
        "Valider la visibilité du buste et les repères sous charge",
    ),
    Exercise(
        "step-up",
        "Montée sur step",
        "Jambes",
        "later",
        "Profil, support visible",
        "Distinguer le pied de travail et les changements de côté",
        aliases=("Step-up",),
    ),
    Exercise(
        "leg-press",
        "Presse à cuisses",
        "Jambes",
        "later",
        "Profil, machine dégagée",
        "Vérifier que la machine laisse le genou visible",
    ),
    Exercise(
        "romanian-deadlift",
        "Soulevé de terre roumain",
        "Jambes",
        "later",
        "Profil",
        "Valider le suivi de la charnière de hanche et de la charge",
        aliases=("RDL",),
    ),
    Exercise(
        "deadlift",
        "Soulevé de terre à la barre",
        "Jambes",
        "later",
        "Profil",
        "Distinguer les départs du sol et le retour debout",
        aliases=("Deadlift",),
    ),
    Exercise(
        "barbell-hip-thrust",
        "Hip thrust à la barre",
        "Jambes",
        "later",
        "Profil, hanche dégagée",
        "Vérifier la visibilité de la hanche derrière les disques",
    ),
    Exercise(
        "push-up",
        "Pompes",
        "Poussée",
        "next",
        "Profil",
        "Flexion du coude et position du tronc",
        aliases=("Pompe", "Push-up"),
    ),
    Exercise(
        "knee-push-up",
        "Pompes sur les genoux",
        "Poussée",
        "next",
        "Profil",
        "Flexion du coude et ligne épaule–hanche–genou",
    ),
    Exercise(
        "barbell-bench-press",
        "Développé couché à la barre",
        "Poussée",
        "later",
        "Profil, coude visible",
        "Valider les occultations du banc et de la barre",
        aliases=("Développé couché",),
    ),
    Exercise(
        "dumbbell-bench-press",
        "Développé couché avec haltères",
        "Poussée",
        "later",
        "Profil ou trois quarts",
        "Vérifier que les poignets et les coudes restent visibles",
    ),
    Exercise(
        "dumbbell-shoulder-press",
        "Développé épaules avec haltères",
        "Poussée",
        "later",
        "Face",
        "Contrôler la visibilité des poignets au-dessus de la tête",
    ),
    Exercise(
        "dips",
        "Dips aux barres parallèles",
        "Poussée",
        "later",
        "Profil",
        "Valider que les barres laissent le coude et l’épaule visibles",
        aliases=("Dips",),
    ),
    Exercise(
        "pull-up",
        "Tractions en pronation",
        "Tirage",
        "next",
        "Profil ou trois quarts, barre et tête visibles",
        "Angle du coude et montée du buste",
        aliases=("Tractions", "Pull-up"),
    ),
    Exercise(
        "chin-up",
        "Tractions en supination",
        "Tirage",
        "later",
        "Profil ou trois quarts",
        "Compter le cycle et confirmer la prise séparément",
        aliases=("Chin-up",),
    ),
    Exercise(
        "one-arm-dumbbell-row",
        "Rowing unilatéral avec haltère",
        "Tirage",
        "later",
        "Profil du bras actif",
        "Valider le suivi du coude malgré le banc et le buste",
        aliases=("Rowing haltère",),
    ),
    Exercise(
        "lat-pulldown",
        "Tirage vertical à la poulie",
        "Tirage",
        "later",
        "Face, machine dégagée",
        "Valider le suivi des coudes et des poignets",
    ),
    Exercise(
        "dumbbell-curl",
        "Curl biceps avec haltères",
        "Bras et épaules",
        "next",
        "Profil, bras proche de la caméra",
        "Flexion du coude et déplacement du bras",
        aliases=("Curl biceps", "Curl haltères"),
    ),
    Exercise(
        "dumbbell-lateral-raise",
        "Élévations latérales avec haltères",
        "Bras et épaules",
        "next",
        "Face",
        "Élévation du bras par rapport au buste",
        aliases=("Élévations latérales",),
    ),
    Exercise(
        "dumbbell-front-raise",
        "Élévations frontales avec haltères",
        "Bras et épaules",
        "next",
        "Profil",
        "Élévation du bras par rapport au buste",
        aliases=("Élévations frontales",),
    ),
    Exercise(
        "cable-triceps-pushdown",
        "Extension triceps à la poulie",
        "Bras et épaules",
        "later",
        "Profil, coude dégagé",
        "Valider la visibilité du bras près de la poulie",
    ),
    Exercise(
        "crunch",
        "Crunch au sol",
        "Gainage et abdos",
        "next",
        "Profil, au niveau du sol",
        "Variation d’inclinaison du haut du buste",
    ),
    Exercise(
        "front-plank",
        "Gainage ventral sur les avant-bras",
        "Gainage et abdos",
        "next",
        "Profil",
        "Durée du maintien et visibilité de la ligne du corps",
        "duration",
        aliases=("Gainage", "Planche"),
    ),
    Exercise(
        "side-plank",
        "Gainage latéral sur l’avant-bras",
        "Gainage et abdos",
        "later",
        "Face au buste",
        "Séparer les maintiens gauche et droit",
        "duration",
        aliases=("Gainage latéral",),
    ),
)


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
