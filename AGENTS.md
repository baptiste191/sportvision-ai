# SportVision AI contributor guide

## Code and language

- Use English for identifiers, code comments, docstrings, test names, and technical contributor documentation.
- Keep interface labels, CLI output, and user-facing help in French.
- Use the local Mac workflow described in `docs/cahier-des-charges.md` as the product baseline.

## Architecture and analysis contract

- `capture/` reads video files with OpenCV. `pose_video.py` adapts MediaPipe and yields source-video timestamps in milliseconds with normalized landmarks from the oriented image.
- `squat.py` owns the angle geometry, cycle detection, and minimum pose coverage. The CLI and web app share those rules. Keep this logic testable with timestamped samples and without a video or model.
- `web/app.py` owns local uploads, previews, and API responses. The browser renders the pose trace and the results retained for the current video.
- The knee angle is the internal angle between the thigh and shin. A smaller value indicates greater estimated knee flexion in the image plane. Compare the same visible side and movement phase. The depth tolerance belongs to the selected personal goal and is independent of the repetition detection thresholds.

## Verification and delivery

- Install dependencies with `uv sync --locked`. Before a pull request, run `uv run --locked ruff check src tests`, `uv run --locked pytest -q`, and `node --test tests/depth-goal.test.mjs`.
- For changes to geometry, tracking, decoding, or video playback, record a local video check alongside synthetic tests. Keep personal clips, private exports, and model weights out of Git and CI artifacts. Use generated or authorized fixtures in CI.
- Use short-lived branches and focused commits. Describe visible changes, executed tests, and known limitations in the pull request.
