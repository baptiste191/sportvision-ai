import argparse
import asyncio
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from hashlib import sha256
from os import getenv
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import ClientDisconnect

from sportvision_ai.training.api import router as training_router
from sportvision_ai.training.supabase_store import SupabaseConfig, SupabaseError
from sportvision_ai.web.analysis import analyze_clip

MAX_UPLOAD_BYTES = 256 * 1024 * 1024
ASSETS = Path(__file__).with_name("assets")


def asset_prefix(directory: Path) -> str:
    """Version the asset tree together so relative module imports share its revision."""
    digest = sha256()
    for path in sorted(directory.iterdir()):
        if path.is_file():
            digest.update(path.name.encode())
            digest.update(sha256(path.read_bytes()).digest())
    return f"/assets/{digest.hexdigest()[:16]}"


def create_app() -> FastAPI:
    """Create the local application and its temporary media session."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with TemporaryDirectory(prefix="sportvision-") as directory:
            app.state.session = Path(directory)
            yield

    app = FastAPI(
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
        telemetry={"tracing": False, "metrics": False, "logs": False},
    )
    app.state.supabase = SupabaseConfig.from_env()
    app.state.training_db = getenv("SPORTVISION_DB", "data/training.sqlite3")
    app.include_router(training_router)

    @app.exception_handler(RequestValidationError)
    async def redact_login_validation(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        if request.url.path == "/api/v1/training/login":
            return JSONResponse(
                {"detail": "Vérifie les informations de connexion."}, status_code=422
            )
        return await request_validation_exception_handler(request, error)

    @app.exception_handler(SupabaseError)
    def handle_supabase_error(request: Request, error: SupabaseError) -> JSONResponse:
        if error.status in {400, 401, 403}:
            return JSONResponse(
                {"detail": "Connexion invalide ou expirée."}, status_code=401
            )
        if error.status == 429:
            return JSONResponse(
                {"detail": "Trop de requêtes. Réessaie dans un instant."},
                status_code=429,
            )
        return JSONResponse(
            {"detail": "Le carnet synchronisé est indisponible."}, status_code=503
        )

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    build_assets = asset_prefix(ASSETS)
    app.mount(build_assets, StaticFiles(directory=ASSETS), name="build-assets")
    app.mount("/assets", StaticFiles(directory=ASSETS), name="assets")
    busy = asyncio.Lock()
    active_preview: Path | None = None

    def page(name: str) -> HTMLResponse:
        contents = (ASSETS / name).read_text(encoding="utf-8")
        return HTMLResponse(
            contents.replace('="/assets/', f'="{build_assets}/'),
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/")
    def index() -> HTMLResponse:
        return page("index.html")

    @app.get("/entrainements", include_in_schema=False)
    def training_page() -> HTMLResponse:
        return page("training.html")

    @app.get("/api/preview/{preview_key}")
    def video(preview_key: str) -> FileResponse:
        path = active_preview
        if path is None or path.stem != preview_key:
            raise HTTPException(404, "Vidéo indisponible.")
        return FileResponse(
            path, media_type="video/mp4", headers={"Cache-Control": "private, no-store"}
        )

    @app.post("/api/analyze")
    async def analyze(request: Request) -> dict[str, object]:
        nonlocal active_preview
        if request.headers.get("x-sportvision-client") != "local":
            raise HTTPException(403, "Utilise la page locale de SportVision AI.")
        if request.headers.get("content-type") != "application/octet-stream":
            raise HTTPException(415, "Sélectionne un fichier vidéo.")
        if busy.locked():
            raise HTTPException(409, "Une analyse est déjà en cours.")
        async with busy:
            try:
                declared_size = int(request.headers.get("content-length", "0"))
            except ValueError as error:
                raise HTTPException(400, "Taille de fichier invalide.") from error
            if declared_size > MAX_UPLOAD_BYTES:
                raise HTTPException(413, "Le fichier dépasse la limite de 256 Mio.")

            preview_key = uuid4().hex
            session = request.app.state.session
            preview = session / f"{preview_key}.mp4"
            try:
                with TemporaryDirectory(dir=session) as upload_dir:
                    source = Path(upload_dir) / "source.mp4"
                    total = 0
                    with source.open("wb") as file:
                        async for chunk in request.stream():
                            total += len(chunk)
                            if total > MAX_UPLOAD_BYTES:
                                raise HTTPException(
                                    413, "Le fichier dépasse la limite de 256 Mio."
                                )
                            file.write(chunk)
                    if total == 0:
                        raise HTTPException(400, "Le fichier vidéo est vide.")
                    report = await run_in_threadpool(analyze_clip, source, preview)
            except ClientDisconnect as error:
                preview.unlink(missing_ok=True)
                raise HTTPException(400, "Le transfert a été interrompu.") from error
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                preview.unlink(missing_ok=True)
                raise HTTPException(
                    422, "FFmpeg n’a pas pu générer l’aperçu vidéo."
                ) from error
            except (OSError, ValueError, RuntimeError) as error:
                preview.unlink(missing_ok=True)
                raise HTTPException(422, str(error)) from error

            old_preview = active_preview
            active_preview = preview
            if old_preview is not None:
                old_preview.unlink(missing_ok=True)
            return {**report, "preview_url": f"/api/preview/{preview_key}"}

    return app


def main() -> None:
    """Run the local server on the loopback interface."""
    parser = argparse.ArgumentParser(description="Démarrer l’interface SportVision AI.")
    parser.add_argument(
        "--port", type=int, default=8765, help="Port de l’interface locale."
    )
    args = parser.parse_args()
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
