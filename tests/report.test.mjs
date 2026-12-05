import assert from "node:assert/strict";
import { test } from "node:test";

import { createExport, summarizeRepetitions } from "../src/sportvision_ai/web/assets/report.mjs";

test("summarizes descent tempo and the bottom angle range", () => {
  const reps = [
    { start_ms: 750, bottom_ms: 1200, minimum_angle_deg: 76.1 },
    { start_ms: 2000, bottom_ms: 2750, minimum_angle_deg: 49.8 },
  ];
  assert.deepEqual(summarizeRepetitions(reps), {
    mean_descent_ms: 600, bottom_angle_min_deg: 50, bottom_angle_max_deg: 76,
  });
});

test("exports measurements without pose coordinates or temporary video URLs", () => {
  const result = createExport("clip.mp4", {
    status: "insufficient_signal",
    usable_pose_fraction: 0.3,
    repetitions: [],
    poses: ["private frame"],
    preview_url: "/api/preview/private",
  });
  assert.equal(result.video, "clip.mp4");
  assert.equal(result.repetition_count, null);
  assert.equal(result.summary, null);
  assert.equal(Object.hasOwn(result, "poses"), false);
  assert.equal(Object.hasOwn(result, "preview_url"), false);
});
