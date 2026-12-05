export function summarizeRepetitions(repetitions) {
  if (repetitions.length === 0) return null;
  let descentMs = 0;
  let minAngle = Infinity;
  let maxAngle = -Infinity;
  for (const rep of repetitions) {
    descentMs += rep.bottom_ms - rep.start_ms;
    minAngle = Math.min(minAngle, rep.minimum_angle_deg);
    maxAngle = Math.max(maxAngle, rep.minimum_angle_deg);
  }
  return {
    mean_descent_ms: Math.round(descentMs / repetitions.length),
    bottom_angle_min_deg: Math.round(minAngle),
    bottom_angle_max_deg: Math.round(maxAngle),
  };
}

export function createExport(filename, report) {
  return {
    schema_version: 1,
    video: filename,
    status: report.status,
    usable_pose_fraction: report.usable_pose_fraction,
    repetition_count: report.status === "completed" ? report.repetitions.length : null,
    summary: summarizeRepetitions(report.repetitions),
    repetitions: report.repetitions,
  };
}
