import { hasVisibleKnee } from "./depth-goal.mjs";

const MIN_COMPARABLE_REPETITIONS = 3;
// Review thresholds flag variation within a set. They are not technique standards.
const DEPTH_REVIEW_DEG = 12;
const DESCENT_REVIEW_MS = 250;
const DESCENT_REVIEW_FRACTION = 0.3;

function reviewMetric(samples, kind, reviewThreshold) {
  if (samples.length < MIN_COMPARABLE_REPETITIONS) return null;
  const ordered = [...samples].sort((a, b) => a.value - b.value);
  const reference = ordered[Math.floor((ordered.length - 1) / 2)];
  const mostDifferent = samples.reduce((largest, sample) =>
    Math.abs(sample.value - reference.value) > Math.abs(largest.value - reference.value)
      ? sample : largest, reference);
  const delta = mostDifferent.value - reference.value;
  const severity = Math.abs(delta) / reviewThreshold(reference.value);
  return {
    kind,
    severity,
    delta,
    compared: samples.length,
    repetitionIndex: mostDifferent.index,
    referenceIndex: reference.index,
    phase: kind === "depth" ? "bottom_ms" : "start_ms",
  };
}

export function reviewSquatSet(repetitions, poseAt) {
  const bySide = { left: [], right: [] };
  const descents = [];
  repetitions.forEach((rep, index) => {
    const bottom = poseAt(rep.bottom_ms);
    if (!hasVisibleKnee(bottom)) return;
    bySide[bottom.side].push({ index, value: bottom.angle });
    const start = poseAt(rep.start_ms);
    if (hasVisibleKnee(start) && start.side === bottom.side && rep.bottom_ms > rep.start_ms) {
      descents.push({ index, value: rep.bottom_ms - rep.start_ms, side: bottom.side });
    }
  });

  const side = bySide.left.length >= bySide.right.length ? "left" : "right";
  // A minority of usable repetitions is insufficient for feedback on the set.
  const minimumCoverage = Math.ceil(repetitions.length * 0.6);
  const depth = bySide[side].length >= minimumCoverage
    ? reviewMetric(bySide[side], "depth", () => DEPTH_REVIEW_DEG)
    : null;
  const sameSideDescents = descents.filter((sample) => sample.side === side);
  const tempo = sameSideDescents.length >= minimumCoverage
    ? reviewMetric(sameSideDescents, "tempo", (typical) =>
      Math.max(DESCENT_REVIEW_MS, typical * DESCENT_REVIEW_FRACTION))
    : null;

  const observations = [depth, tempo].filter(Boolean);
  return {
    positives: observations.filter((item) => item.severity < 1).map((item) => item.kind),
    priority: observations.reduce((top, item) =>
      item.severity >= 1 && (!top || item.severity > top.severity) ? item : top, null),
  };
}
