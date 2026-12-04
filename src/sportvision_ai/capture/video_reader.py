from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter

import cv2


@contextmanager
def open_video(video_path: Path) -> Iterator[cv2.VideoCapture]:
    """Open a video and ensure its resources are released.

    Args:
        video_path: Path to the video file.

    Yields:
        An opened OpenCV video capture object.

    Raises:
        OSError: If the video cannot be opened.
    """
    video = cv2.VideoCapture(str(video_path))

    try:
        if not video.isOpened():
            raise OSError(f"Unable to open video: {video_path}")

        yield video

    finally:
        video.release()


def get_video_metadata(video_path: Path) -> dict[str, int | float | None]:
    """Extract metadata from a video file.

    Args:
        video_path: Path to the video file.

    Returns:
        A dictionary containing FPS, width, height, frame count
        and duration in seconds.

    Raises:
        OSError: If the video cannot be opened.
    """
    with open_video(video_path) as video:
        fps = video.get(cv2.CAP_PROP_FPS)
        width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frame_count = int(video.get(cv2.CAP_PROP_FRAME_COUNT))

        return {
            "fps": fps,
            "width": width,
            "height": height,
            "frame_count": frame_count,
            "duration": frame_count / fps if fps > 0 else None,
        }


def inspect_first_frame(
    video_path: Path,
) -> dict[str, tuple[int, ...] | str | int | float | list[int]]:
    """Inspect the first frame of a video.

    Args:
        video_path: Path to the video file.

    Returns:
        A dictionary containing frame properties and pixel statistics.

    Raises:
        OSError: If the video cannot be opened or the frame cannot be read.
    """
    with open_video(video_path) as video:
        success, frame = video.read()

        if not success or frame is None:
            raise OSError(f"Unable to read first frame: {video_path}")

        return {
            "shape": frame.shape,
            "dtype": str(frame.dtype),
            "ndim": frame.ndim,
            "size": frame.size,
            "nbytes": frame.nbytes,
            "first_pixel": frame[0, 0].tolist(),
            "min_value": int(frame.min()),
            "max_value": int(frame.max()),
            "mean_value": float(frame.mean()),
        }


def analyze_video_stream(video_path: Path) -> dict[str, int | float]:
    """Analyze video decoding performance.

    Args:
        video_path: Path to the video file.

    Returns:
        A dictionary containing decoding performance and brightness statistics.

    Raises:
        OSError: If the video cannot be opened or contains no readable frames.
    """
    with open_video(video_path) as video:
        frames_read = 0
        total_brightness = 0.0

        start = perf_counter()

        while True:
            success, frame = video.read()

            if not success or frame is None:
                break

            frames_read += 1
            total_brightness += float(frame.mean())

        processing_time = perf_counter() - start

        if frames_read == 0:
            raise OSError(f"No readable frames in video: {video_path}")

        processing_fps = frames_read / processing_time if processing_time > 0 else 0.0

        average_brightness = total_brightness / frames_read

        return {
            "frames_read": frames_read,
            "processing_time": processing_time,
            "processing_fps": processing_fps,
            "average_brightness": average_brightness,
        }


def play_video(video_path: Path) -> None:
    """Play a video in an OpenCV window.

    Args:
        video_path: Path to the video file.

    Raises:
        OSError: If the video cannot be opened.
    """
    try:
        with open_video(video_path) as video:
            fps = video.get(cv2.CAP_PROP_FPS)
            delay = max(1, round(1000 / fps)) if fps > 0 else 33

            while True:
                success, frame = video.read()

                if not success or frame is None:
                    break

                cv2.imshow("SportVision AI", frame)

                key = cv2.waitKey(delay)

                if key & 0xFF == ord("q"):
                    break

    finally:
        cv2.destroyAllWindows()
