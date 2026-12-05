import pytest

from sportvision_ai.squat import SquatCounter, SquatResult, count_squats, knee_angle


def test_knee_angle() -> None:
    assert knee_angle((0, -2), (0, 0), (1, 0)) == pytest.approx(90)
    assert knee_angle((0, -2), (0, 0), (0, 4)) == pytest.approx(180)
    assert knee_angle((0, 0), (0, 0), (1, 0)) is None


def test_counts_full_repetitions_with_ordered_timestamps() -> None:
    cycle = [175, 175, 140, 125, 100, 90, 90, 100, 135, 155, 175, 175]
    result = count_squats((i * 100, angle) for i, angle in enumerate(cycle * 2))
    assert len(result.repetitions) == 2
    assert result.usable_fraction == 1
    assert result.repetitions[0].minimum_angle_deg == 90
    for rep in result.repetitions:
        assert rep.start_ms < rep.bottom_ms < rep.end_ms


def test_ignores_partial_cycles_at_video_boundaries() -> None:
    angles = [90, 90, 140, 175, 175, 140, 110, 95, 95]
    assert not count_squats(
        (i * 100, angle) for i, angle in enumerate(angles)
    ).repetitions


def test_pose_loss_breaks_a_repetition() -> None:
    angles = [175, 175, 140, 95, 95, None, None, None, None, 155, 175, 175]
    result = count_squats((i * 100, angle) for i, angle in enumerate(angles))
    assert not result.repetitions
    assert result.usable_samples == 8


def test_empty_signal() -> None:
    result = count_squats([])
    assert result.usable_fraction == 0
    assert not result.repetitions
    assert not result.has_usable_pose


@pytest.mark.parametrize("usable_samples, expected", [(64, False), (65, True)])
def test_pose_coverage_threshold(usable_samples: int, expected: bool) -> None:
    assert SquatResult(100, usable_samples, []).has_usable_pose is expected


def test_streaming_counter_emits_each_completed_repetition_once() -> None:
    counter = SquatCounter()
    angles = [175, 175, 140, 110, 95, 95, 140, 170, 175, 175, 175]
    emitted = []
    for index, angle in enumerate(angles):
        if repetition := counter.feed(index * 100, angle):
            emitted.append(repetition)

    snapshot = counter.result()
    assert len(emitted) == 1
    assert emitted == snapshot.repetitions
    assert snapshot == count_squats((i * 100, angle) for i, angle in enumerate(angles))

    for index, angle in enumerate(angles, start=len(angles)):
        counter.feed(index * 100, angle)
    assert len(counter.result().repetitions) == 2
    assert snapshot.repetitions == emitted
