export function nearestPose(poses, ms) {
  if (!poses?.length) return undefined;
  let left = 0;
  let right = poses.length;
  while (left < right) {
    const middle = Math.floor((left + right) / 2);
    if (poses[middle].time_ms < ms) left = middle + 1;
    else right = middle;
  }
  const after = poses[left] ?? poses.at(-1);
  const before = poses[left - 1] ?? poses[0];
  const nearest = ms - before.time_ms < after.time_ms - ms ? before : after;
  return Math.abs(nearest.time_ms - ms) <= 120 ? nearest : undefined;
}
