import json
import sys
from pathlib import Path

import pytest

from sportvision_ai import main as cli
from sportvision_ai.squat import Repetition, SquatResult


@pytest.mark.parametrize("usable_samples, expected_count", [(10, 1), (2, None)])
def test_cli_saves_count_only_for_usable_pose(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    usable_samples: int,
    expected_count: int | None,
) -> None:
    video = tmp_path / "input.mp4"
    model = tmp_path / "pose.task"
    output = tmp_path / "report.json"
    video.touch()
    model.touch()
    monkeypatch.setattr(
        sys,
        "argv",
        ["sportvision-ai", str(video), "--model", str(model), "--json", str(output)],
    )
    monkeypatch.setattr(cli, "get_video_metadata", lambda _: {"fps": 30})
    monkeypatch.setattr(cli, "iter_knee_angles", lambda *_: iter(()))
    monkeypatch.setattr(
        cli,
        "count_squats",
        lambda _: SquatResult(10, usable_samples, [Repetition(0, 1000, 2000, 90)]),
    )

    cli.main()

    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["repetition_count"] == expected_count
    assert len(report["repetitions"]) == (expected_count or 0)
    assert report["status"] == (
        "insufficient_signal" if expected_count is None else "completed"
    )
