"""Single-user journal storage for the local edition."""

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

from sportvision_ai.training.models import Workout, WorkoutInput
from sportvision_ai.training.store import StoreConflict, WorkoutFilter

SCHEMA = """
create table if not exists workouts (
    id text primary key,
    kind text not null check (kind in ('planned', 'completed')),
    day text not null,
    payload text not null,
    source_plan_id text unique references workouts(id) on delete restrict,
    check (source_plan_id is null or kind = 'completed')
);
create index if not exists workouts_day_idx on workouts(day, id);
"""


def from_row(row: sqlite3.Row) -> Workout:
    return Workout(
        **json.loads(row["payload"]), id=row["id"], source_plan_id=row["source_plan_id"]
    )


class SQLiteStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        try:
            db.row_factory = sqlite3.Row
            db.execute("pragma foreign_keys = on")
            db.executescript(SCHEMA)
            with db:
                yield db
        except sqlite3.IntegrityError as error:
            raise StoreConflict from error
        finally:
            db.close()

    def list_workouts(
        self, filters: WorkoutFilter, *, limit: int, offset: int
    ) -> list[Workout]:
        clauses, values = [], []
        for condition, value in [
            ("kind = ?", filters.kind),
            ("day >= ?", filters.start),
            ("day <= ?", filters.end),
            ("json_extract(payload, '$.sport') = ?", filters.sport),
        ]:
            if value is not None:
                clauses.append(condition)
                values.append(str(value))
        where = "where " + " and ".join(clauses) if clauses else ""
        order = "asc" if filters.ascending else "desc"
        with self.connection() as db:
            rows = db.execute(
                f"select * from workouts {where} order by day {order}, id {order} limit ? offset ?",
                (*values, limit, offset),
            ).fetchall()
        return [from_row(row) for row in rows]

    def get(self, workout_id: UUID) -> Workout | None:
        with self.connection() as db:
            row = db.execute(
                "select * from workouts where id = ?", (str(workout_id),)
            ).fetchone()
        return from_row(row) if row else None

    def create(self, data: WorkoutInput, source_plan_id: UUID | None = None) -> Workout:
        workout_id = uuid4()
        with self.connection() as db:
            db.execute(
                "insert into workouts (id, kind, day, payload, source_plan_id) values (?, ?, ?, ?, ?)",
                (
                    str(workout_id),
                    data.kind,
                    data.day.isoformat(),
                    data.model_dump_json(),
                    str(source_plan_id) if source_plan_id else None,
                ),
            )
        return Workout(
            **data.model_dump(), id=workout_id, source_plan_id=source_plan_id
        )

    def replace(self, workout_id: UUID, data: WorkoutInput) -> Workout | None:
        with self.connection() as db:
            row = db.execute(
                "update workouts set day = ?, payload = ? where id = ? and kind = ? returning *",
                (
                    data.day.isoformat(),
                    data.model_dump_json(),
                    str(workout_id),
                    data.kind,
                ),
            ).fetchone()
        return from_row(row) if row else None

    def delete(self, workout_id: UUID) -> bool:
        with self.connection() as db:
            return (
                db.execute(
                    "delete from workouts where id = ?", (str(workout_id),)
                ).rowcount
                == 1
            )

    def completed_plans(self, ids: list[UUID]) -> set[UUID]:
        if not ids:
            return set()
        placeholders = ",".join("?" for _ in ids)
        with self.connection() as db:
            rows = db.execute(
                f"select source_plan_id from workouts where source_plan_id in ({placeholders})",
                tuple(map(str, ids)),
            ).fetchall()
        return {UUID(row["source_plan_id"]) for row in rows}
