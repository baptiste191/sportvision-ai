"""Supabase Data API adapter using the signed-in user's access token."""

import json
from dataclasses import dataclass
from os import getenv
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from sportvision_ai.training.models import Workout, WorkoutInput
from sportvision_ai.training.store import StoreConflict, WorkoutFilter

WORKOUT_COLUMNS = "id,kind,sport,title,day,notes,entries,source_plan_id"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


http = build_opener(NoRedirect())


class SupabaseError(Exception):
    def __init__(self, status: int) -> None:
        self.status = status


@dataclass(frozen=True)
class SupabaseConfig:
    url: str
    publishable_key: str

    @classmethod
    def from_env(cls) -> "SupabaseConfig | None":
        url = getenv("SUPABASE_URL", "").rstrip("/")
        key = getenv("SUPABASE_PUBLISHABLE_KEY", "")
        if not url and not key:
            return None
        parsed = urlsplit(url)
        loopback = parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        if (
            not key.startswith("sb_publishable_")
            or not parsed.hostname
            or (parsed.scheme != "https" and not (loopback and parsed.scheme == "http"))
            or parsed.username
            or parsed.password
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise RuntimeError("Set a valid SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY.")
        return cls(url, key)

    def request(
        self, method, path, *, token=None, data=None, query=(), representation=False
    ):
        headers = {"apikey": self.publishable_key, "Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if representation:
            headers["Prefer"] = "return=representation"
        if data is not None:
            headers["Content-Type"] = "application/json"
        suffix = "?" + urlencode(query) if query else ""
        request = Request(
            self.url + path + suffix,
            method=method,
            headers=headers,
            data=json.dumps(data).encode() if data is not None else None,
        )
        try:
            with http.open(request, timeout=15) as response:
                body = response.read()
                return json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            if error.code == 409:
                raise StoreConflict from error
            if error.code == 400 and b"invalid_credentials" in body:
                raise SupabaseError(401) from error
            raise SupabaseError(error.code) from error
        except (URLError, TimeoutError, ValueError) as error:
            raise SupabaseError(503) from error

    def sign_in(self, email: str, password: str) -> str:
        result = self.request(
            "POST",
            "/auth/v1/token",
            query={"grant_type": "password"},
            data={"email": email, "password": password},
        )
        return result["access_token"]


class SupabaseStore:
    def __init__(self, config: SupabaseConfig, token: str) -> None:
        self.config = config
        self.token = token

    def records(self, method, query=(), data=None) -> list[Workout]:
        rows = self.config.request(
            method,
            "/rest/v1/workouts",
            token=self.token,
            query=[("select", WORKOUT_COLUMNS), *query],
            data=data,
            representation=True,
        )
        return [Workout.model_validate(row) for row in rows]

    def list_workouts(
        self, filters: WorkoutFilter, *, limit: int, offset: int
    ) -> list[Workout]:
        order = "asc" if filters.ascending else "desc"
        query = [
            ("order", f"day.{order},id.{order}"),
            ("limit", limit),
            ("offset", offset),
        ]
        for field, operator, value in [
            ("kind", "eq", filters.kind),
            ("day", "gte", filters.start),
            ("day", "lte", filters.end),
            ("sport", "eq", filters.sport),
        ]:
            if value is not None:
                query.append((field, f"{operator}.{value}"))
        return self.records("GET", query)

    def get(self, workout_id: UUID) -> Workout | None:
        return next(iter(self.records("GET", [("id", f"eq.{workout_id}")])), None)

    def create(self, data: WorkoutInput, source_plan_id: UUID | None = None) -> Workout:
        payload = data.model_dump(mode="json")
        if source_plan_id:
            payload["source_plan_id"] = str(source_plan_id)
        return self.records("POST", data=payload)[0]

    def replace(self, workout_id: UUID, data: WorkoutInput) -> Workout | None:
        query = [("id", f"eq.{workout_id}"), ("kind", f"eq.{data.kind}")]
        payload = data.model_dump(mode="json", exclude={"kind"})
        return next(iter(self.records("PATCH", query, payload)), None)

    def delete(self, workout_id: UUID) -> bool:
        return bool(self.records("DELETE", [("id", f"eq.{workout_id}")]))

    def completed_plans(self, ids: list[UUID]) -> set[UUID]:
        if not ids:
            return set()
        filter_value = "in.(" + ",".join(map(str, ids)) + ")"
        rows = self.config.request(
            "GET",
            "/rest/v1/workouts",
            token=self.token,
            query={"select": "source_plan_id", "source_plan_id": filter_value},
        )
        return {UUID(row["source_plan_id"]) for row in rows}
