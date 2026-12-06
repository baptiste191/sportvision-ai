const DISPLAY_PAGE = 15;
const KIND_LABELS = {
  strength: "Renforcement",
  mobility: "Mobilité",
  stretch: "Étirement",
  balance: "Équilibre",
};
const collator = new Intl.Collator("fr", { sensitivity: "base" });

export const normalizeExercise = (value) => value.normalize("NFKD").toLowerCase()
  .replace(/\p{Mark}+/gu, "").replace(/[^a-z0-9]+/g, " ").trim();

export function filterLibrary(catalog, filters) {
  const terms = normalizeExercise(filters.search ?? "").split(/\s+/).filter(Boolean);
  return catalog.filter((item) => {
    const searchable = normalizeExercise([
      item.name, item.id, ...(item.aliases ?? []), ...item.muscles, item.equipment, item.group,
    ].join(" "));
    return (!filters.kind || item.kind === filters.kind)
      && (!filters.muscle || (filters.primary
        ? item.muscles[0] === filters.muscle : item.muscles.includes(filters.muscle)))
      && (!filters.equipment || item.equipment === filters.equipment)
      && (!filters.goal || item.goals.includes(filters.goal))
      && (!filters.video || item.analysis === "available")
      && terms.every((term) => searchable.includes(term));
  });
}

function exerciseRow(item, onAdd) {
  const row = document.createElement("li");
  const content = document.createElement("div");
  const title = document.createElement("h3");
  title.textContent = item.name;
  const subtitle = document.createElement("p");
  subtitle.textContent = `${KIND_LABELS[item.kind]} · ${item.muscles[0]} · ${item.equipment}`;
  content.append(title, subtitle);
  if (item.muscles.length > 1) {
    const secondary = document.createElement("p");
    secondary.textContent = `Travaille aussi : ${item.muscles.slice(1).join(", ")}`;
    content.append(secondary);
  }
  if (item.cue) {
    const cue = document.createElement("p");
    cue.className = "exercise-cue";
    cue.textContent = item.cue;
    content.append(cue);
  }
  if (item.analysis === "available") {
    const videoLabel = document.createElement("p");
    videoLabel.className = "exercise-video-label";
    videoLabel.textContent = "Analyse vidéo disponible";
    content.append(videoLabel);
  }
  const action = document.createElement("button");
  action.className = "quiet";
  action.type = "button";
  action.textContent = "Ajouter";
  action.setAttribute("aria-label", `Ajouter ${item.name} à une séance`);
  action.addEventListener("click", () => onAdd(item));
  row.append(content, action);
  return row;
}

export function mountLibrary(catalog, onAdd) {
  const element = (id) => document.getElementById(`exercise-${id}`);
  const filters = {
    search: element("search"), kind: element("kind"), muscle: element("muscle"),
    equipment: element("equipment"), goal: element("goal"), video: element("video"),
    primary: element("primary"),
  };
  const muscles = new Set(catalog.flatMap((item) => item.muscles));
  const equipment = new Set(catalog.map((item) => item.equipment));
  for (const [select, options] of [[filters.muscle, muscles], [filters.equipment, equipment]]) {
    for (const name of [...options].sort(collator.compare)) select.append(new Option(name, name));
  }
  const sorted = [...catalog].sort((a, b) => collator.compare(a.name, b.name));
  const results = element("results");
  const more = element("more");
  let limit = DISPLAY_PAGE;
  function render() {
    const selection = Object.fromEntries(Object.entries(filters).map(([key, field]) =>
      [key, field.type === "checkbox" ? field.checked : field.value]));
    filters.primary.disabled = !selection.muscle;
    const matching = filterLibrary(sorted, selection);
    const count = matching.length;
    element("count").textContent = count === 1 ? "1 exercice" : `${count} exercices`;
    element("empty").hidden = count > 0;
    element("foot-note").hidden = selection.goal !== "runner-foot";
    more.hidden = limit >= count;
    results.replaceChildren(...matching.slice(0, limit).map((item) => exerciseRow(item, onAdd)));
  }

  for (const field of Object.values(filters)) {
    field.addEventListener("input", () => {
      limit = DISPLAY_PAGE;
      render();
    });
  }
  more.addEventListener("click", () => {
    limit += DISPLAY_PAGE;
    render();
  });
  element("reset").addEventListener("click", () => {
    for (const field of Object.values(filters)) {
      if (field.type === "checkbox") field.checked = false;
      else field.value = "";
    }
    limit = DISPLAY_PAGE;
    render();
    filters.search.focus();
  });
  render();
}
