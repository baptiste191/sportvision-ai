"""Compact JSON client for the SportVision training API."""

import argparse
import getpass
import json
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request

from sportvision_ai.training.supabase_store import http

DEFAULT_URL = "http://127.0.0.1:8765"


def session_path() -> Path:
    return Path(
        os.getenv("SPORTVISION_SESSION_FILE", "~/.sportvision-ai/session.json")
    ).expanduser()


def store_session(base: str, token: str) -> None:
    path = session_path()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as file:
        temporary = Path(file.name)
        try:
            json.dump({"server": base, "token": token}, file)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def access_token(base: str) -> str | None:
    token = os.getenv("SPORTVISION_TOKEN")
    if token:
        return token
    try:
        session = json.loads(session_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    return session.get("token") if session.get("server") == base else None


def request(base: str, method: str, path: str, data=None, query=None, token=None):
    target = urlsplit(base)
    if (
        not target.hostname
        or target.username
        or target.password
        or target.path
        or target.query
        or target.fragment
        or (
            target.scheme != "https"
            and not (
                target.scheme == "http"
                and target.hostname in {"localhost", "127.0.0.1", "::1"}
            )
        )
    ):
        raise ValueError("Utilise une URL HTTPS ou une adresse locale.")
    headers = {"Accept": "application/json", "X-SportVision-Client": "cli"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    suffix = (
        "?" + urlencode({k: v for k, v in query.items() if v is not None})
        if query
        else ""
    )
    payload = json.dumps(data).encode() if data is not None else None
    with http.open(
        Request(
            base + "/api/v1" + path + suffix,
            data=payload,
            headers=headers,
            method=method,
        ),
        timeout=30,
    ) as response:
        return None if response.status == 204 else json.load(response)


def read_payload(path: str):
    return (
        json.load(sys.stdin)
        if path == "-"
        else json.loads(Path(path).read_text(encoding="utf-8"))
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        description="Lire et gérer les séances SportVision AI."
    )
    root.add_argument("--url", default=os.getenv("SPORTVISION_URL", DEFAULT_URL))
    root.add_argument("--pretty", action="store_true", help="Indenter la réponse JSON.")
    sub = root.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("list", help="Lister les séances.")
    exercises = sub.add_parser(
        "exercises", help="Rechercher dans la bibliothèque d’exercices."
    )
    exercises.add_argument("--search")
    exercises.add_argument(
        "--kind", choices=["strength", "mobility", "stretch", "balance"]
    )
    exercises.add_argument("--muscle")
    exercises.add_argument("--primary-only", action="store_true")
    exercises.add_argument("--equipment")
    exercises.add_argument("--goal", choices=["runner-foot", "runner-hips"])
    listing.add_argument("--kind", choices=["planned", "completed"])
    listing.add_argument("--sport", choices=["strength", "running", "tennis", "other"])
    listing.add_argument("--limit", type=int, default=10)
    listing.add_argument("--offset", type=int, default=0)
    context = sub.add_parser(
        "context", help="Lire les statistiques, l’historique et les plans."
    )
    for command in (listing, context):
        command.add_argument("--start", help="Date de début au format AAAA-MM-JJ.")
        command.add_argument("--end", help="Date de fin au format AAAA-MM-JJ.")
    context.add_argument("--exercise")
    context.add_argument(
        "--today", help="Date locale de référence au format AAAA-MM-JJ."
    )
    for name in ("get", "delete", "replace", "complete"):
        command = sub.add_parser(name)
        command.add_argument("id", type=parse_uuid)
        if name in {"replace", "complete"}:
            command.add_argument("file", help="Fichier JSON ou - pour stdin.")
    sub.add_parser("add", help="Enregistrer une séance ou un plan.").add_argument(
        "file", help="Fichier JSON ou - pour stdin."
    )
    sub.add_parser("login", help="Ouvrir une session Supabase.").add_argument("email")
    sub.add_parser("logout", help="Effacer le jeton enregistré localement.")
    return root


def parse_uuid(value: str) -> str:
    from uuid import UUID

    return str(UUID(value))


def main() -> None:
    root = parser()
    args = root.parse_args()
    base = args.url.rstrip("/")
    command = args.command
    try:
        if command == "login":
            result = request(
                base,
                "POST",
                "/training/login",
                {
                    "email": args.email,
                    "password": getpass.getpass("Mot de passe Supabase : "),
                },
            )
            store_session(base, result["access_token"])
            result = {"authenticated": True}
        elif command == "logout":
            session_path().unlink(missing_ok=True)
            result = {"authenticated": False}
        else:
            token = access_token(base)
            if command in {"context", "list", "exercises"}:
                path = {
                    "context": "/planning/context",
                    "list": "/workouts",
                    "exercises": "/exercises",
                }[command]
                excluded = {"command", "url", "pretty"}
                result = request(
                    base,
                    "GET",
                    path,
                    query={k: v for k, v in vars(args).items() if k not in excluded},
                    token=token,
                )
            else:
                method = {
                    "get": "GET",
                    "add": "POST",
                    "replace": "PUT",
                    "complete": "POST",
                    "delete": "DELETE",
                }[command]
                path = "/workouts" if command == "add" else f"/workouts/{args.id}"
                if command == "complete":
                    path += "/complete"
                payload = read_payload(args.file) if hasattr(args, "file") else None
                result = request(base, method, path, payload, token=token)
        print(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=2 if args.pretty else None,
                separators=None if args.pretty else (",", ":"),
            )
        )
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        root.exit(1, f"HTTP {error.code} {detail}\n")
    except (OSError, URLError, ValueError, TimeoutError) as error:
        root.exit(1, f"Commande impossible. {error}\n")


if __name__ == "__main__":
    main()
