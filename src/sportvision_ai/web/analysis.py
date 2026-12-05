"""Prepare and analyze a single local media file for browser playback."""

import shutil
import subprocess
from collections.abc import Iterator
from dataclasses import asdict
from pathlib import Path

from sportvision_ai.capture.video_reader import get_video_metadata
from sportvision_ai.pose_video import get_default_model, iter_video_poses
from sportvision_ai.squat import Sample, count_squats

MAX_VIDEO_SECONDS = 120


def encode_preview(source: Path, preview: Path) -> None:
    """Create a bounded, seekable H.264 preview with a local input protocol."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise OSError("FFmpeg est nécessaire pour préparer la vidéo.")

    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-i",
            str(source),
            "-map",
            "0:v:0",
            "-map_metadata",
            "-1",
            "-an",
            "-t",
            str(MAX_VIDEO_SECONDS + 1),
            "-vf",
            "scale=960:960:force_original_aspect_ratio=decrease:force_divisible_by=2",
            "-fps_mode",
            "vfr",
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


def analyze_clip(source: Path, preview: Path) -> dict[str, object]:
    """Analyze the same encoded frames and timeline that the browser will display."""
    # MediaRecorder files may have no duration until remuxed or encoded.
    encode_preview(source, preview)
    metadata = get_video_metadata(preview)
    duration = metadata["duration"]
    if duration is None or not 0 < duration <= MAX_VIDEO_SECONDS:
        raise ValueError(
            f"Choisis une vidéo lisible de {MAX_VIDEO_SECONDS} secondes maximum."
        )

    model_path = get_default_model()
    poses = []

    def angles() -> Iterator[Sample]:
        for pose in iter_video_poses(preview, model_path):
            poses.append(asdict(pose))
            yield pose.time_ms, pose.angle

    result = count_squats(angles())
    if not result.samples:
        raise ValueError("Aucune image lisible dans cette vidéo.")

    usable = result.has_usable_pose
    return {
        "status": "completed" if usable else "insufficient_signal",
        "usable_pose_fraction": round(result.usable_fraction, 3),
        "repetitions": [asdict(rep) for rep in result.repetitions] if usable else [],
        "poses": poses,
    }
