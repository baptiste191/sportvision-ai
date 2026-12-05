import shutil
import subprocess
from pathlib import Path

import pytest

from sportvision_ai.capture.video_reader import get_video_metadata
from sportvision_ai.pose_video import PoseFrame
from sportvision_ai.web import analysis


def test_normalizes_streamed_webm_before_pose_analysis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        pytest.skip("FFmpeg is needed to generate a streaming WebM fixture.")

    source = tmp_path / "source.mp4"
    source.write_bytes(
        subprocess.check_output(
            [
                ffmpeg,
                "-nostdin",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=color=black:size=64x48:rate=15:duration=1",
                "-c:v",
                "libvpx",
                "-f",
                "webm",
                "pipe:1",
            ],
            timeout=30,
        )
    )
    preview = tmp_path / "preview.mp4"
    model = tmp_path / "pose.task"

    def fake_pose_extraction(video_path: Path, model_path: Path):
        assert video_path == preview
        assert model_path == model
        assert get_video_metadata(video_path)["duration"] == pytest.approx(1)
        yield PoseFrame(0, None, {})

    monkeypatch.setattr(analysis, "get_default_model", lambda: model)
    monkeypatch.setattr(analysis, "iter_video_poses", fake_pose_extraction)

    report = analysis.analyze_clip(source, preview)

    assert preview.is_file()
    assert report["status"] == "insufficient_signal"
    assert report["poses"] == [
        {"time_ms": 0, "angle": None, "points": {}, "side": None}
    ]
