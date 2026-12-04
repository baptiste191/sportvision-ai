"""MediaPipe pose extraction from local videos decoded with OpenCV."""

from collections.abc import Iterator
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

import cv2

from sportvision_ai.capture.video_reader import open_video
from sportvision_ai.squat import Sample, knee_angle

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_lite/float16/1/pose_landmarker_lite.task"
)
MODEL_SHA256 = "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"
DEFAULT_MODEL = Path("data/models/pose_landmarker_lite.task")
MIN_VISIBILITY = 0.55
TARGET_FPS = 15
LANDMARKS = {
    11: "left_shoulder",
    12: "right_shoulder",
    23: "left_hip",
    24: "right_hip",
    25: "left_knee",
    26: "right_knee",
    27: "left_ankle",
    28: "right_ankle",
}


@dataclass(frozen=True)
class PoseFrame:
    """A sampled frame with normalized visible landmarks and a measured knee angle."""

    time_ms: int
    angle: float | None
    points: dict[str, tuple[float, float]]
    side: str | None = None


def get_default_model() -> Path:
    """Return the cached model or download and verify the pinned model artifact."""
    if DEFAULT_MODEL.is_file():
        model_data = DEFAULT_MODEL.read_bytes()
        if sha256(model_data).hexdigest() != MODEL_SHA256:
            raise OSError(f"Le modèle local est invalide : {DEFAULT_MODEL}")
        return DEFAULT_MODEL

    with urlopen(MODEL_URL, timeout=30) as response:
        model_data = response.read(8 * 1024 * 1024)
    if sha256(model_data).hexdigest() != MODEL_SHA256:
        raise OSError("Le fichier téléchargé ne correspond pas au modèle attendu.")

    DEFAULT_MODEL.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=DEFAULT_MODEL.parent, delete=False) as model_file:
        temporary_path = Path(model_file.name)
        try:
            model_file.write(model_data)
            model_file.close()
            temporary_path.replace(DEFAULT_MODEL)
        finally:
            temporary_path.unlink(missing_ok=True)
    return DEFAULT_MODEL


def iter_knee_angles(video_path: Path, model_path: Path) -> Iterator[Sample]:
    """Yield source timestamps and knee angles for repetition detection."""
    for frame in iter_video_poses(video_path, model_path):
        yield frame.time_ms, frame.angle


def iter_video_poses(video_path: Path, model_path: Path) -> Iterator[PoseFrame]:
    """Yield sampled poses in source-video order, including frames without a pose."""
    from mediapipe import Image, ImageFormat
    from mediapipe.tasks.python import BaseOptions, vision

    options = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(model_path)),
        running_mode=vision.RunningMode.VIDEO,
        num_poses=1,
    )

    with (
        open_video(video_path) as video,
        vision.PoseLandmarker.create_from_options(options) as model,
    ):
        # OpenCV's file backend applies MP4 rotation metadata where supported.
        fps = video.get(cv2.CAP_PROP_FPS)
        fps = fps if isfinite(fps) and fps > 0 else 30.0
        stride = max(1, round(fps / TARGET_FPS))
        index, previous_time = -1, -1
        preferred_leg = None
        while video.grab():
            index += 1
            if index % stride:
                continue
            success, frame = video.retrieve()
            if not success or frame is None:
                break

            decoder_time = video.get(cv2.CAP_PROP_POS_MSEC)
            time_ms = round(decoder_time) if isfinite(decoder_time) else -1
            if time_ms <= previous_time:
                time_ms = max(previous_time + 1, round(1000 * index / fps))
            previous_time = time_ms

            height, width = frame.shape[:2]
            if max(height, width) > 720:
                scale = 720 / max(height, width)
                frame = cv2.resize(
                    frame,
                    (max(1, round(width * scale)), max(1, round(height * scale))),
                    interpolation=cv2.INTER_AREA,
                )
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = Image(image_format=ImageFormat.SRGB, data=rgb)
            result = model.detect_for_video(image, time_ms)
            if not result.pose_landmarks:
                yield PoseFrame(time_ms, None, {})
                continue

            pose = result.pose_landmarks[0]
            points = {
                name: (round(pose[index].x, 5), round(pose[index].y, 5))
                for index, name in LANDMARKS.items()
                if (pose[index].visibility or 0.0) >= MIN_VISIBILITY
                and 0 <= pose[index].x <= 1
                and 0 <= pose[index].y <= 1
            }
            legs = [(23, 25, 27), (24, 26, 28)]
            visibility = [min(pose[i].visibility or 0.0 for i in leg) for leg in legs]
            best_leg = max(range(len(legs)), key=visibility.__getitem__)
            if preferred_leg is None or visibility[preferred_leg] < MIN_VISIBILITY:
                preferred_leg = best_leg
            if visibility[preferred_leg] < MIN_VISIBILITY:
                yield PoseFrame(time_ms, None, points)
                continue

            hip, knee, ankle = (
                (pose[i].x * width, pose[i].y * height) for i in legs[preferred_leg]
            )
            angle = knee_angle(hip, knee, ankle)
            side = ("left", "right")[preferred_leg] if angle is not None else None
            yield PoseFrame(
                time_ms, round(angle, 2) if angle is not None else None, points, side
            )
