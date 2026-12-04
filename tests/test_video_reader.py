from pathlib import Path

import pytest

from sportvision_ai.capture.video_reader import (
    analyze_video_stream,
    get_video_metadata,
    inspect_first_frame,
    open_video,
)


def test_open_video_invalid_path() -> None:
    video_path = Path("nonexistent_video.mp4")

    with pytest.raises(OSError), open_video(video_path):
        pass


def test_get_video_metadata_invalid_path() -> None:
    video_path = Path("nonexistent_video.mp4")

    with pytest.raises(OSError):
        get_video_metadata(video_path)


def test_inspect_first_frame_invalid_path() -> None:
    video_path = Path("nonexistent_video.mp4")

    with pytest.raises(OSError):
        inspect_first_frame(video_path)


def test_analyze_video_stream_invalid_path() -> None:
    video_path = Path("nonexistent_video.mp4")

    with pytest.raises(OSError):
        analyze_video_stream(video_path)
