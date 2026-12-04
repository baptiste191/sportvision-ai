import argparse
import asyncio
import shutil
import subprocess
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import ClientDisconnect

from sportvision_ai.capture.video_reader import get_video_metadata
from sportvision_ai.pose_video import get_default_model, iter_video_poses
from sportvision_ai.squat import Sample, count_squats

MAX_UPLOAD_BYTES = 256 * 1024 * 1024
MAX_VIDEO_SECONDS = 120
ASSETS = Path(__file__).with_name("assets")


def analyze_clip(source: Path, preview: Path) -> dict[str, object]:
    """Analyze an uploaded clip and encode its browser-compatible preview."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise OSError(
            "FFmpeg est nécessaire pour préparer la vidéo dans le navigateur."
        )

    metadata = get_video_metadata(source)
    duration = metadata["duration"]
    if duration is None or not 0 < duration <= MAX_VIDEO_SECONDS:
        raise ValueError(
            f"Choisis une vidéo lisible de {MAX_VIDEO_SECONDS} secondes maximum."
        )

    model_path = get_default_model()
    poses = []

    def angles() -> Iterator[Sample]:
        for pose in iter_video_poses(source, model_path):
            poses.append(
                {
                    "time_ms": pose.time_ms,
                    "angle": pose.angle,
                    "points": pose.points,
                    "side": pose.side,
                }
            )
            yield pose.time_ms, pose.angle

    result = count_squats(angles())
    if not result.samples:
        raise ValueError("Aucune image lisible dans cette vidéo.")

    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-map_metadata",
            "-1",
            "-an",
            "-vf",
            "scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "fast",
            "-movflags",
            "+faststart",
            str(preview),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    usable = result.has_usable_pose
    return {
        "status": "completed" if usable else "insufficient_signal",
        "usable_pose_fraction": round(result.usable_fraction, 3),
        "repetitions": [asdict(rep) for rep in result.repetitions] if usable else [],
        "poses": poses,
    }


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
        openapi_url=None,
        lifespan=lifespan,
        telemetry={"tracing": False, "metrics": False, "logs": False},
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.mount("/assets", StaticFiles(directory=ASSETS), name="assets")
    busy = asyncio.Lock()
    active_preview: Path | None = None

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(
            ASSETS / "index.html", headers={"Cache-Control": "no-store"}
        )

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
