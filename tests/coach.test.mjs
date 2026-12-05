import assert from "node:assert/strict";
import { test } from "node:test";

import { reviewSquatSet } from "../src/sportvision_ai/web/assets/coach.mjs";
import { mountCoach } from "../src/sportvision_ai/web/assets/coach-view.mjs";
import { nearestPose } from "../src/sportvision_ai/web/assets/pose-trace.mjs";

function review(angles, durations, sides = angles.map(() => "left")) {
  const poseSamples = new Map();
  const repetitions = angles.map((angle, index) => {
    const start_ms = index * 3000;
    const bottom_ms = start_ms + durations[index];
    const side = sides[index];
    const points = Object.fromEntries(
      ["hip", "knee", "ankle"].map((joint) => [`${side}_${joint}`, [0.5, 0.5]]),
    );
    poseSamples.set(start_ms, { angle: 170, side, points });
    if (angle != null) poseSamples.set(bottom_ms, { angle, side, points });
    return { start_ms, bottom_ms };
  });
  return reviewSquatSet(repetitions, (time) => poseSamples.get(time));
}

test("praises observable consistency and chooses one depth passage to review", () => {
  const result = review([65, 66, 94, 64], [800, 900, 850, 820]);
  assert.deepEqual(result.positives, ["tempo"]);
  assert.equal(result.priority.kind, "depth");
  assert.equal(result.priority.repetitionIndex, 2);
  assert.equal(result.priority.referenceIndex, 0);
  assert.equal(result.priority.phase, "bottom_ms");
});

test("prioritizes an inconsistent descent and seeks to its start", () => {
  const result = review([65, 66, 63, 64], [800, 850, 400, 820]);
  assert.deepEqual(result.positives, ["depth"]);
  assert.equal(result.priority.kind, "tempo");
  assert.equal(result.priority.repetitionIndex, 2);
  assert.equal(result.priority.phase, "start_ms");
});

test("stays neutral when fewer than three or only a minority can be compared on one side", () => {
  assert.deepEqual(review([65, 87], [800, 900]), { positives: [], priority: null });
  assert.deepEqual(review(
    [60, 65, 62, 70, 95, 55], [800, 820, 810, 830, 420, 600],
    ["left", "left", "left", "right", "right", "right"],
  ), { positives: [], priority: null });
});

test("does not invent a correction when tempo and depth are both consistent", () => {
  const result = review([62, 67, 63, 64], [800, 850, 790, 820]);
  assert.deepEqual(result, { positives: ["depth", "tempo"], priority: null });
});

test("uses a measured pose at the selected moment and skips a tracking gap", () => {
  const poses = [{ time_ms: 0 }, { time_ms: 50 }, { time_ms: 500 }];
  assert.equal(nearestPose(poses, 29), poses[1]);
  assert.equal(nearestPose(poses, 270), undefined);
  assert.equal(nearestPose(poses, 540), poses[2]);
});

test("the coach shows a cue and opens the flagged bottom beside the reference", () => {
  const elements = new Map([
    "coach-positive", "coach-priority", "coach-observation", "coach-cue", "coach-replay",
  ].map((id) => [id, new EventTarget()]));
  const originalDocument = globalThis.document;
  globalThis.document = { getElementById: (id) => elements.get(id) };
  try {
    let replayed;
    const render = mountCoach((passage) => { replayed = passage; });
    const repetitions = [
      { start_ms: 0, bottom_ms: 800 },
      { start_ms: 2000, bottom_ms: 2800 },
      { start_ms: 4000, bottom_ms: 4800 },
    ];
    const points = { left_hip: [0.5, 0.4], left_knee: [0.5, 0.6], left_ankle: [0.5, 0.8] };
    const poseAt = (time) => ({ angle: time === 4800 ? 90 : 65, side: "left", points });
    render({ repetitions, status: "completed" }, poseAt, (ms) => `${ms / 1000} s`);

    assert.match(elements.get("coach-positive").textContent, /rythme régulier/);
    assert.match(elements.get("coach-observation").textContent, /répétition 3 \(4.8 s\)/);
    assert.match(elements.get("coach-cue").textContent, /prochaine série/);
    elements.get("coach-replay").dispatchEvent(new Event("click"));
    assert.deepEqual(
      [replayed.repetitionIndex, replayed.referenceIndex, replayed.phase], [2, 1, "bottom_ms"],
    );
    render({ repetitions: [], status: "insufficient_signal" }, poseAt, String);
    assert.equal(elements.get("coach-replay").hidden, true);
  } finally {
    globalThis.document = originalDocument;
  }
});
