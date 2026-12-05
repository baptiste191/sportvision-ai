import { reviewSquatSet } from "./coach.mjs";

const positiveLabels = {
  depth: "Tu retrouves une flexion similaire au point bas.",
  tempo: "Tu gardes un rythme régulier à la descente.",
};

export function mountCoach(onReviewPassage) {
  const positive = document.getElementById("coach-positive");
  const heading = document.getElementById("coach-priority");
  const observation = document.getElementById("coach-observation");
  const cue = document.getElementById("coach-cue");
  const replay = document.getElementById("coach-replay");
  let selected;

  replay.addEventListener("click", () => {
    if (selected) onReviewPassage(selected);
  });

  return (report, poseAt, seconds) => {
    const { repetitions } = report;
    const review = reviewSquatSet(repetitions, poseAt);
    selected = review.priority;
    replay.hidden = !selected;
    positive.hidden = review.positives.length === 0;
    positive.textContent = review.positives.map((kind) => positiveLabels[kind]).join(" ");

    if (selected) {
      const shown = repetitions[selected.repetitionIndex];
      const reference = selected.referenceIndex + 1;
      const number = selected.repetitionIndex + 1;
      const time = seconds(shown[selected.phase], 1);
      const comparable = `Sur les ${selected.compared} répétitions comparables,`;
      if (selected.kind === "depth") {
        replay.textContent = "Comparer les points bas";
        heading.textContent = "Retrouve le même point bas";
        const flexion = selected.delta > 0 ? "moins" : "plus";
        observation.textContent = `${comparable} ton genou est ${flexion} fléchi à la répétition ${number} (${time}) qu’à la répétition ${reference}, représentative de ton point bas dans ce clip.`;
        cue.textContent = `Sur la prochaine série, essaie de retrouver le point bas de ta répétition ${reference}, si cette amplitude est confortable.`;
      } else {
        replay.textContent = "Revoir les descentes";
        heading.textContent = "Garde le même rythme de descente";
        const tempo = selected.delta > 0 ? "plus lentement" : "plus vite";
        observation.textContent = `${comparable} tu descends ${tempo} à la répétition ${number} (${time}) qu’à la répétition ${reference}, proche de ton rythme habituel.`;
        cue.textContent = `Prends la descente de ta répétition ${reference} comme repère et essaie de retrouver ce rythme à chaque répétition.`;
      }
      return;
    }

    observation.textContent = "";
    if (review.positives.length) {
      heading.textContent = "Garde les repères qui sont réguliers";
      cue.textContent = "Sur la prochaine série, cherche à reproduire ce qui était stable dans tes répétitions comparables.";
    } else if (report.status === "completed" && repetitions.length < 3) {
      heading.textContent = "Fais au moins trois répétitions complètes";
      cue.textContent = "Commence et termine debout dans le cadre. Je pourrai comparer tes répétitions sur la même série.";
    } else {
      heading.textContent = "Il me faut une prise plus lisible";
      cue.textContent = "Filme de profil, caméra fixe, avec les hanches, les genoux et les pieds visibles. Fais au moins trois répétitions complètes.";
    }
  };
}
