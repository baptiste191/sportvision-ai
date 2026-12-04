"""Squat geometry and repetition detection using timestamped knee angles."""

from collections import deque
from collections.abc import Iterable
from dataclasses import dataclass
from math import acos, degrees, hypot
from statistics import median

type Point = tuple[float, float]
type Sample = tuple[int, float | None]

STANDING_ANGLE = 158
BOTTOM_ANGLE = 115
MAX_GAP_MS = 350
MIN_REP_MS = 500
MIN_USABLE_POSE_FRACTION = 0.65


@dataclass(frozen=True)
class Repetition:
    """A complete squat with source-video timestamps in milliseconds."""

    start_ms: int
    bottom_ms: int
    end_ms: int
    minimum_angle_deg: float


@dataclass(frozen=True)
class SquatResult:
    """Detected repetitions and counts of sampled and usable video frames."""

    samples: int
    usable_samples: int
    repetitions: list[Repetition]

    @property
    def usable_fraction(self) -> float:
        """Return the share of samples with a measured knee angle."""
        return self.usable_samples / self.samples if self.samples else 0.0

    @property
    def has_usable_pose(self) -> bool:
        """Indicate whether there is enough pose coverage to report repetitions."""
        return self.usable_fraction >= MIN_USABLE_POSE_FRACTION


def knee_angle(hip: Point, knee: Point, ankle: Point) -> float | None:
    """Return the internal knee angle in degrees or None for a zero-length segment."""
    thigh_x, thigh_y = hip[0] - knee[0], hip[1] - knee[1]
    shin_x, shin_y = ankle[0] - knee[0], ankle[1] - knee[1]
    denominator = hypot(thigh_x, thigh_y) * hypot(shin_x, shin_y)
    if denominator == 0:
        return None
    cosine = (thigh_x * shin_x + thigh_y * shin_y) / denominator
    return degrees(acos(max(-1.0, min(1.0, cosine))))


def count_squats(samples: Iterable[Sample]) -> SquatResult:
    """Count complete standing-to-bottom-to-standing cycles in time order."""
    repetitions = []
    recent_angles: deque[float] = deque(maxlen=3)
    sample_count = usable_count = 0
    last_visible = start = None
    lowest_time = 0
    lowest_angle = 180.0
    reached_bottom = False

    for time_ms, angle in samples:
        sample_count += 1
        if angle is None:
            continue
        usable_count += 1
        if last_visible is not None and time_ms - last_visible > MAX_GAP_MS:
            start = None
            reached_bottom = False
            recent_angles.clear()
        last_visible = time_ms
        recent_angles.append(angle)
        smoothed = median(recent_angles)

        if smoothed >= STANDING_ANGLE:
            if reached_bottom and start is not None and time_ms - start >= MIN_REP_MS:
                repetitions.append(
                    Repetition(start, lowest_time, time_ms, round(lowest_angle, 1))
                )
            start = time_ms
            reached_bottom = False
            lowest_angle = 180.0
        elif start is not None:
            if smoothed < lowest_angle:
                lowest_angle = smoothed
                lowest_time = time_ms
            if smoothed <= BOTTOM_ANGLE:
                reached_bottom = True

    return SquatResult(sample_count, usable_count, repetitions)
