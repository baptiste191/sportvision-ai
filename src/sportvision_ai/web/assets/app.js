import { mountCamera } from "./camera.mjs";
import { mountCoach } from "./coach-view.mjs";
import { assessDepthGoal } from "./depth-goal.mjs";
import { nearestPose } from "./pose-trace.mjs";
import { createExport, summarizeRepetitions } from "./report.mjs";

const byId = (id) => document.getElementById(id);
const form = byId("upload");
const fileInput = byId("file");
const submit = byId("submit");
const status = byId("status");
const workspace = byId("workspace");
const video = byId("video");
const overlay = byId("overlay");
const repetitionList = byId("reps");
const comparison = byId("comparison");
const targetSelect = byId("target");
const referenceSelect = byId("reference");
const phaseSelect = byId("phase");
const goalEnabled = byId("goal-enabled");
const goalTolerance = byId("goal-tolerance");
const viewers = [
  { video, canvas: byId("canvas") },
  { video: byId("target-video"), canvas: byId("target-canvas") },
  { video: byId("reference-video"), canvas: byId("reference-canvas") },
];
const links = [
  ["left_shoulder", "right_shoulder"], ["left_hip", "right_hip"],
  ["left_shoulder", "left_hip"], ["right_shoulder", "right_hip"],
  ["left_hip", "left_knee"], ["right_hip", "right_knee"],
  ["left_knee", "left_ankle"], ["right_knee", "right_ankle"],
];
const seconds = (ms, maxDigits = 2) =>
  (ms / 1000).toLocaleString("fr-FR", { maximumFractionDigits: maxDigits }) + " s";
let report;
let reportFilename;
let coachComparisonKind;

const poseAt = (ms) => nearestPose(report?.poses, ms);

function draw(viewer, mediaTime = viewer.video.currentTime) {
  const screen = viewer.video;
  const canvas = viewer.canvas;
  const width = screen.clientWidth;
  const height = screen.clientHeight;
  const scale = window.devicePixelRatio || 1;
  const pixelWidth = Math.round(width * scale);
  const pixelHeight = Math.round(height * scale);
  if (canvas.width !== pixelWidth) canvas.width = pixelWidth;
  if (canvas.height !== pixelHeight) canvas.height = pixelHeight;
  const context = canvas.getContext("2d");
  context.setTransform(scale, 0, 0, scale, 0, 0);
  context.clearRect(0, 0, width, height);
  if (!overlay.checked || !screen.videoWidth || !width || !height) return;

  const pose = poseAt(mediaTime * 1000);
  if (!pose) return;
  const fit = Math.min(width / screen.videoWidth, height / screen.videoHeight);
  const imageWidth = screen.videoWidth * fit;
  const imageHeight = screen.videoHeight * fit;
  const point = ([x, y]) => [
    (width - imageWidth) / 2 + x * imageWidth,
    (height - imageHeight) / 2 + y * imageHeight,
  ];
  context.lineWidth = 2.5;
  context.strokeStyle = "#c9fc78";
  context.fillStyle = "#c9fc78";
  for (const [from, to] of links) {
    if (!pose.points[from] || !pose.points[to]) continue;
    context.beginPath();
    context.moveTo(...point(pose.points[from]));
    context.lineTo(...point(pose.points[to]));
    context.stroke();
  }
  for (const coordinates of Object.values(pose.points)) {
    const [x, y] = point(coordinates);
    context.beginPath();
    context.arc(x, y, 4, 0, Math.PI * 2);
    context.fill();
  }
  if (coachComparisonKind === "depth" && screen !== video) {
    const knee = pose.points[`${pose.side}_knee`];
    if (knee) {
      context.strokeStyle = "#ffdd94";
      context.beginPath();
      context.arc(...point(knee), 9, 0, Math.PI * 2);
      context.stroke();
    }
  }
}

for (const viewer of viewers) {
  const redraw = () => draw(viewer);
  for (const event of ["loadeddata", "seeked", "timeupdate", "emptied"]) {
    viewer.video.addEventListener(event, redraw);
  }
  new ResizeObserver(redraw).observe(viewer.video);
  if (viewer.video.requestVideoFrameCallback) {
    const onFrame = (_, metadata) => {
      draw(viewer, metadata.mediaTime);
      viewer.video.requestVideoFrameCallback(onFrame);
    };
    viewer.video.requestVideoFrameCallback(onFrame);
  }
}
overlay.addEventListener("change", () => viewers.forEach((viewer) => draw(viewer)));

const showCoach = mountCoach(({ repetitionIndex, referenceIndex, phase, kind }) => {
  coachComparisonKind = kind;
  targetSelect.value = String(repetitionIndex);
  referenceSelect.value = String(referenceIndex);
  phaseSelect.value = phase;
  overlay.checked = true;
  for (const viewer of viewers.slice(1)) viewer.video.controls = kind === "tempo";
  showComparison();
  showDepthGoal();
  for (const viewer of viewers) draw(viewer);

  const focus = byId("coach-focus");
  focus.textContent = kind === "depth"
    ? "Compare les deux genoux entourés au point bas, sur la répétition à revoir et ton repère."
    : "Lance les deux lecteurs depuis le début de la descente et compare leur rythme.";
  focus.hidden = false;
  byId("comparison-heading").focus();
});

function showComparison() {
  const targetIndex = Number(targetSelect.value);
  const referenceIndex = Number(referenceSelect.value);
  const phase = phaseSelect.value;
  const target = report.repetitions[targetIndex];
  const reference = report.repetitions[referenceIndex];
  const pairs = [
    [viewers[1], byId("target-caption"), targetIndex, target],
    [viewers[2], byId("reference-caption"), referenceIndex, reference],
  ];
  for (const [viewer, caption, index, rep] of pairs) {
    viewer.video.pause();
    const seek = () => { viewer.video.currentTime = rep[phase] / 1000; };
    viewer.video.onloadedmetadata = seek;
    if (viewer.video.readyState >= 1) seek();
    const angle = poseAt(rep[phase])?.angle;
    caption.textContent = `Répétition ${index + 1} · ${seconds(rep[phase], 1)}` +
      (angle == null ? " · angle indisponible" : ` · ${Math.round(angle)}° au genou`);
  }

  const targetAngle = poseAt(target[phase])?.angle;
  const referenceAngle = poseAt(reference[phase])?.angle;
  const descentDiff = (target.bottom_ms - target.start_ms) -
    (reference.bottom_ms - reference.start_ms);
  const delta = targetAngle == null || referenceAngle == null
    ? "Écart d’angle indisponible."
    : `Écart d’angle au genou de ${Math.abs(Math.round(targetAngle - referenceAngle))}°.`;
  byId("difference").textContent = `${delta} Écart de durée de descente de ${seconds(Math.abs(descentDiff))}.`;
}

function showDepthGoal() {
  const content = byId("goal-content");
  content.hidden = !goalEnabled.checked;
  if (content.hidden) return;

  const repetitions = report.repetitions;
  const referenceIndex = Number(referenceSelect.value);
  const tolerance = Number(goalTolerance.value);
  const result = assessDepthGoal(
    repetitions.map((rep) => poseAt(rep.bottom_ms)), referenceIndex, tolerance,
  );
  const rows = byId("goal-rows");
  rows.replaceChildren();
  const reference = byId("goal-reference");
  const feedback = byId("goal-feedback");
  const referenceLabel = `Répétition ${referenceIndex + 1} à ${seconds(repetitions[referenceIndex].bottom_ms, 1)}`;
  reference.textContent = result
    ? `${referenceLabel} · cible de ${result.referenceAngle}° au point bas`
    : referenceLabel;
  if (!result) {
    feedback.textContent = "Le genou de référence est trop peu visible au point bas. Choisis une autre répétition.";
    return;
  }

  const comparable = result.rows.filter(({ status }) => ["within", "shallower", "deeper"].includes(status));
  const within = comparable.filter(({ status }) => status === "within").length;
  const outside = comparable.length - within;
  if (!comparable.length) {
    feedback.textContent = "Aucun autre point bas comparable avec le même genou visible.";
  } else if (outside) {
    feedback.textContent = `${within} sur ${comparable.length} dans ta plage. Pour la prochaine série, essaie de retrouver le point bas de ta répétition de référence à chaque descente.`;
  } else {
    feedback.textContent = `${within} sur ${comparable.length} dans ta plage. Garde ce même repère de profondeur pour la prochaine série.`;
  }

  const statusLabels = {
    reference: "Référence",
    within: "Dans la plage",
    shallower: "Genou moins fléchi",
    deeper: "Genou plus fléchi",
    unavailable: "Angle non comparable",
  };
  result.rows.forEach(({ status, delta }, index) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.state = status;
    const title = document.createElement("strong");
    title.textContent = `Répétition ${index + 1}`;
    const assessment = document.createElement("span");
    const magnitude = delta === undefined ? "" : ` · ${delta > 0 ? "+" : delta < 0 ? "−" : ""}${Math.abs(delta)}°`;
    assessment.textContent = statusLabels[status] + magnitude;
    const timestamp = document.createElement("span");
    timestamp.textContent = seconds(repetitions[index].bottom_ms, 1);
    button.append(title, assessment, timestamp);
    button.addEventListener("click", () => {
      targetSelect.value = String(index);
      phaseSelect.value = "bottom_ms";
      video.pause();
      video.currentTime = repetitions[index].bottom_ms / 1000;
      showComparison();
    });
    item.append(button);
    rows.append(item);
  });
}

for (const select of [targetSelect, phaseSelect, referenceSelect]) {
  select.addEventListener("change", () => {
    coachComparisonKind = undefined;
    byId("coach-focus").hidden = true;
    for (const viewer of viewers.slice(1)) viewer.video.controls = false;
    showComparison();
    showDepthGoal();
  });
}
goalEnabled.addEventListener("change", showDepthGoal);
goalTolerance.addEventListener("change", showDepthGoal);

function showResults(result) {
  report = result;
  const usable = result.status === "completed";
  const reps = result.repetitions;
  workspace.hidden = false;
  coachComparisonKind = undefined;
  byId("coach-focus").hidden = true;
  showCoach(result, poseAt, seconds);
  byId("count").textContent = usable ? String(reps.length) : "—";
  byId("save-workout").hidden = !usable || reps.length === 0;
  byId("quality").textContent = `${Math.round(result.usable_pose_fraction * 100)} % des images exploitables`;
  const summary = summarizeRepetitions(reps);
  byId("rep-summary").hidden = !summary;
  if (summary) {
    byId("mean-descent").textContent = seconds(summary.mean_descent_ms);
    byId("bottom-angles").textContent = `${summary.bottom_angle_min_deg}–${summary.bottom_angle_max_deg}°`;
  }
  const notice = byId("notice");
  notice.hidden = usable && reps.length > 0;
  notice.textContent = usable
    ? "Aucun cycle complet détecté."
    : "Suivi insuffisant. Filme de profil, corps entier visible.";
  repetitionList.replaceChildren();
  targetSelect.replaceChildren();
  referenceSelect.replaceChildren();
  reps.forEach((rep, index) => {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    const title = document.createElement("strong");
    title.textContent = `Répétition ${index + 1}`;
    const start = document.createElement("span");
    start.textContent = seconds(rep.start_ms, 1);
    const metrics = document.createElement("small");
    metrics.textContent = `↓ ${seconds(rep.bottom_ms - rep.start_ms)} · ↑ ${seconds(rep.end_ms - rep.bottom_ms)} · min. ${Math.round(rep.minimum_angle_deg)}°`;
    button.append(title, start, metrics);
    button.addEventListener("click", () => {
      repetitionList.querySelector("[aria-current]")?.removeAttribute("aria-current");
      button.setAttribute("aria-current", "true");
      video.pause();
      video.currentTime = rep.start_ms / 1000;
      if (reps.length > 1) {
        targetSelect.value = String(index);
        showComparison();
      }
    });
    item.append(button);
    repetitionList.append(item);
    const label = `Répétition ${index + 1}`;
    targetSelect.add(new Option(label, String(index)));
    referenceSelect.add(new Option(label, String(index)));
  });

  video.src = result.preview_url;
  comparison.hidden = reps.length < 2;
  goalEnabled.checked = false;
  showDepthGoal();
  for (const viewer of viewers.slice(1)) {
    viewer.video.controls = false;
    if (comparison.hidden) {
      viewer.video.removeAttribute("src");
      viewer.video.load();
    } else {
      viewer.video.src = result.preview_url;
    }
  }
  if (!comparison.hidden) {
    targetSelect.value = "1";
    referenceSelect.value = "0";
    phaseSelect.value = "bottom_ms";
    showComparison();
  }
}

byId("export").addEventListener("click", () => {
  const data = createExport(reportFilename, report);
  const blob = new Blob([JSON.stringify(data, null, 2) + "\n"], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${reportFilename.replace(/\.[^.]+$/, "")}-analyse.json`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

byId("save-workout").addEventListener("click", () => {
  sessionStorage.setItem("sportvision-workout-draft", JSON.stringify({
    title: "Squat",
    sport: "strength",
    entries: [{ exercise: "bodyweight-squat", reps: report.repetitions.length }],
  }));
  window.location.assign("/entrainements");
});

const camera = mountCamera(analyzeFile);

async function analyzeFile(file) {
  if (!file || submit.disabled) return;
  submit.disabled = true;
  camera.setBusy(true);
  status.dataset.error = "false";
  status.textContent = "Analyse et préparation de la vidéo en cours…";
  try {
    const response = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream", "X-SportVision-Client": "local" },
      body: file,
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Impossible d’analyser ce fichier.");
    reportFilename = file.name;
    showResults(data);
    status.textContent = `Analyse terminée · ${file.name}`;
  } catch (error) {
    status.dataset.error = "true";
    status.textContent = error.message || "Impossible d’analyser ce fichier.";
  } finally {
    submit.disabled = false;
    camera.setBusy(false);
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  void analyzeFile(fileInput.files[0]);
});
