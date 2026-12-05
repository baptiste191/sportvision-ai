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


class SquatCounter:
    """Consume pose samples as they arrive and emit each complete repetition once."""

    def __init__(self) -> None:
        self._repetitions: list[Repetition] = []
        self._recent_angles: deque[float] = deque(maxlen=3)
        self._sample_count = 0
        self._usable_count = 0
        self._last_visible: int | None = None
        self._start: int | None = None
        self._lowest_time = 0
        self._lowest_angle = 180.0
        self._reached_bottom = False

    def feed(self, time_ms: int, angle: float | None) -> Repetition | None:
        """Consume one sample in time order and return the newly finished cycle."""
        self._sample_count += 1
        if angle is None:
            return None

        self._usable_count += 1
        if self._last_visible is not None and time_ms - self._last_visible > MAX_GAP_MS:
            self._start = None
            self._reached_bottom = False
            self._recent_angles.clear()
        self._last_visible = time_ms
        self._recent_angles.append(angle)
        smoothed = median(self._recent_angles)

        if smoothed >= STANDING_ANGLE:
            repetition = None
            if (
                self._reached_bottom
                and self._start is not None
                and time_ms - self._start >= MIN_REP_MS
            ):
                repetition = Repetition(
                    self._start,
                    self._lowest_time,
                    time_ms,
                    round(self._lowest_angle, 1),
                )
                self._repetitions.append(repetition)
            self._start = time_ms
            self._reached_bottom = False
            self._lowest_angle = 180.0
            return repetition

        if self._start is not None:
            if smoothed < self._lowest_angle:
                self._lowest_angle = smoothed
                self._lowest_time = time_ms
            if smoothed <= BOTTOM_ANGLE:
                self._reached_bottom = True
        return None

    def result(self) -> SquatResult:
        """Return the measurements accumulated so far."""
        return SquatResult(
            self._sample_count, self._usable_count, list(self._repetitions)
        )


def count_squats(samples: Iterable[Sample]) -> SquatResult:
    """Count complete standing-to-bottom-to-standing cycles in time order."""
    counter = SquatCounter()
    for time_ms, angle in samples:
        counter.feed(time_ms, angle)
    return counter.result()
