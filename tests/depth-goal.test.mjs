import assert from "node:assert/strict";
import { test } from "node:test";

import { assessDepthGoal } from "../src/sportvision_ai/web/assets/depth-goal.mjs";

function pose(angle, side = "left") {
  return {
    angle,
    side,
    points: Object.fromEntries(
      ["hip", "knee", "ankle"].map((joint) => [`${side}_${joint}`, [0.5, 0.5]]),
    ),
  };
}

test("classifies signed depth differences using the chosen tolerance", () => {
  const result = assessDepthGoal([pose(70), pose(80), pose(90), pose(55)], 0, 10);
  assert.deepEqual(result, {
    referenceAngle: 70,
    rows: [
      { status: "reference" },
      { status: "within", delta: 10 },
      { status: "shallower", delta: 20 },
      { status: "deeper", delta: -15 },
    ],
  });
});

test("uses the chosen repetition and excludes missing or different-side poses", () => {
  const result = assessDepthGoal([
    pose(88), pose(75), null, pose(70, "right"), { angle: 76, side: "left", points: {} },
  ], 1, 15);
  assert.deepEqual(result, {
    referenceAngle: 75,
    rows: [
      { status: "within", delta: 13 },
      { status: "reference" },
      { status: "unavailable" },
      { status: "unavailable" },
      { status: "unavailable" },
    ],
  });
});

test("withholds feedback when the target knee could not be measured", () => {
  assert.equal(assessDepthGoal([{ angle: 70, points: {} }, pose(71)], 0, 10), null);
  assert.equal(assessDepthGoal([], 0, 10), null);
});
