export function hasVisibleKnee(pose) {
  return Number.isFinite(pose?.angle)
    && (pose.side === "left" || pose.side === "right")
    && ["hip", "knee", "ankle"].every((joint) => pose.points?.[`${pose.side}_${joint}`]);
}

export function assessDepthGoal(bottomPoses, referenceIndex, tolerance) {
  const reference = bottomPoses[referenceIndex];
  if (!hasVisibleKnee(reference)) return null;

  const rows = bottomPoses.map((pose, index) => {
    if (index === referenceIndex) return { status: "reference" };
    if (!hasVisibleKnee(pose) || pose.side !== reference.side) {
      return { status: "unavailable" };
    }

    // The internal knee angle opens as flexion decreases.
    const delta = Math.round(pose.angle - reference.angle);
    if (Math.abs(delta) <= tolerance) return { status: "within", delta };
    return { status: delta > 0 ? "shallower" : "deeper", delta };
  });

  return { referenceAngle: Math.round(reference.angle), rows };
}
