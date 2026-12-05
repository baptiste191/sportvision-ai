const byId = (id) => document.getElementById(id);
const editor = byId("workout-editor");
const fields = editor.elements;
const entries = byId("workout-entries");
const login = byId("training-login");
const status = byId("training-status");
const pages = { completed: null, planned: null };
const CATALOG_SECTIONS = {
  available: "Analysable maintenant",
  next: "Analyse vidéo à ajouter en priorité",
  later: "Analyse vidéo à valider ensuite",
};
let catalog = [];
const normalizeExercise = (value) => value.normalize("NFKD").toLowerCase()
  .replace(/\p{Mark}+/gu, "").replace(/[^a-z0-9]+/g, " ").trim();

function exerciseFor(value) {
  const name = normalizeExercise(value);
  return catalog.find((item) =>
    [item.id, item.name, ...item.aliases].map(normalizeExercise).includes(name));
}

function renderCatalog() {
  const container = byId("analysis-catalog");
  for (const [level, title] of Object.entries(CATALOG_SECTIONS)) {
    const heading = document.createElement("h3");
    heading.textContent = title;
    const list = document.createElement("ul");
    for (const item of catalog.filter(({ analysis }) => analysis === level)) {
      const row = document.createElement("li");
      const name = document.createElement("strong");
      name.textContent = item.name;
      const hint = document.createElement("p");
      hint.textContent = level === "later" ? item.group : `${item.view} · ${item.signal}`;
      row.append(name, hint);
      list.append(row);
    }
    container.append(heading, list);
  }
}
const number = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
const prettyDate = new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric" });
const ISO = new Intl.DateTimeFormat("fr-CA", { year: "numeric", month: "2-digit", day: "2-digit" });
const today = () => {
  const values = Object.fromEntries(ISO.formatToParts(new Date()).map(({ type, value }) => [type, value]));
  return `${values.year}-${values.month}-${values.day}`;
};
let token = sessionStorage.getItem("sportvision-training-token");
let editingId;
let completingId;
let mode = "local";
let listGeneration = 0;

function showStatus(target, text, failed = false) {
  target.textContent = text;
  target.dataset.error = String(failed);
}

async function api(path, { method = "GET", data, signal } = {}) {
  const headers = { "X-SportVision-Client": "journal" };
  if (data) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  const response = await fetch(`/api/v1${path}`, {
    method, headers, signal, body: data ? JSON.stringify(data) : undefined,
  });
  if (response.status === 204) return null;
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401 && mode === "supabase") showLogin();
    const message = typeof result.detail === "string" ? result.detail : "Vérifie les champs de la séance.";
    throw new Error(message);
  }
  return result;
}

function showLogin() {
  token = null;
  listGeneration += 1;
  sessionStorage.removeItem("sportvision-training-token");
  byId("training-content").hidden = true;
  byId("new-workout").hidden = true;
  byId("sign-out").hidden = true;
  login.hidden = false;
}

function appendEntry(values = {}) {
  if (entries.children.length >= 50) return;
  const row = byId("entry-template").content.firstElementChild.cloneNode(true);
  const select = row.querySelector('[name="exercise"]');
  for (const group of new Set(catalog.map((item) => item.group))) {
    const options = document.createElement("optgroup");
    options.label = group;
    for (const item of catalog.filter((exercise) => exercise.group === group)) {
      options.append(new Option(item.name, item.id));
    }
    select.append(options);
  }
  select.value = values.exercise ? exerciseFor(values.exercise)?.id ?? "" : "";
  for (const key of ["reps", "load_kg", "duration_seconds", "effort"]) {
    row.querySelector(`[name="${key}"]`).value = values[key] ?? "";
  }

  const hint = row.querySelector(".entry-hint");
  function updateMeasurement() {
    const item = catalog.find(({ id }) => id === select.value);
    const timed = item?.measurement === "duration";
    for (const [key, active] of [
      ["reps", !timed], ["load_kg", !timed], ["duration_seconds", timed],
    ]) {
      const field = row.querySelector(`[name="${key}"]`);
      field.closest("label").hidden = !active;
      field.disabled = !active;
      field.required = active && key !== "load_kg";
    }
    hint.hidden = Boolean(item || !values.exercise);
    hint.textContent = hint.hidden ? "" : `Ancien nom « ${values.exercise} ». Choisis son équivalent dans le catalogue.`;
  }
  select.addEventListener("change", updateMeasurement);
  updateMeasurement();
  row.querySelector(".remove-entry").addEventListener("click", () => {
    row.remove();
    syncRows();
  });
  entries.append(row);
  syncRows();
  return row;
}

function syncRows() {
  const rows = [...entries.querySelectorAll(".entry")];
  rows.forEach((row, index) => {
    row.querySelector("legend").textContent = `Ligne ${index + 1}`;
    const remove = row.querySelector(".remove-entry");
    remove.disabled = rows.length <= 1;
    remove.setAttribute("aria-label", `Retirer la ligne ${index + 1}`);
  });
  byId("add-entry").disabled = rows.length >= 50;
}

function openEditor(kind, workout = null, complete = false) {
  editor.reset();
  editingId = complete ? null : workout?.id;
  completingId = complete ? workout.id : null;
  fields.title.value = workout?.title ?? "";
  fields.day.value = complete || !workout ? today() : workout.day;
  fields.kind.value = kind;
  fields.kind.disabled = Boolean(editingId || completingId);
  fields.notes.value = workout?.notes ?? "";
  entries.replaceChildren();
  for (const entry of workout?.entries ?? [{}]) appendEntry(entry);
  byId("editor-title").textContent = complete ? "Consigner la réalisation" : editingId
    ? "Modifier la séance" : kind === "planned" ? "Planifier une séance" : "Nouvelle séance";
  showStatus(byId("editor-status"), complete ? "Vérifie les valeurs réelles avant d’enregistrer." : "");
  editor.hidden = false;
  byId("editor-title").focus();
}

function readEntry(row) {
  const input = (name) => row.querySelector(`[name="${name}"]`);
  const numeric = (name) => input(name).disabled || input(name).value === ""
    ? null : input(name).valueAsNumber;
  return {
    exercise: input("exercise").value,
    reps: numeric("reps"), load_kg: numeric("load_kg"), effort: numeric("effort"),
    duration_seconds: numeric("duration_seconds"),
  };
}

function writeButton(label, callback) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "quiet";
  button.textContent = label;
  button.addEventListener("click", callback);
  return button;
}

function renderWorkout(workout, completed) {
  const li = document.createElement("li");
  li.className = "workout-row";
  const date = document.createElement("time");
  date.className = "training-date";
  date.dateTime = workout.day;
  date.textContent = prettyDate.format(new Date(`${workout.day}T12:00:00`));
  const content = document.createElement("div");
  const title = document.createElement("h3");
  title.textContent = workout.title;
  const description = document.createElement("p");
  const names = [...new Set(workout.entries.map(({ exercise }) => exerciseFor(exercise)?.name ?? exercise))];
  description.textContent = [...names, completed ? "Réalisée" : ""].filter(Boolean).join(" · ");
  const actions = document.createElement("div");
  actions.className = "workout-actions";
  actions.append(writeButton("Ouvrir", () => openEditor(workout.kind, workout)));
  if (workout.kind === "planned" && !completed) {
    actions.append(writeButton("Consigner la réalisation", () => openEditor("completed", workout, true)));
  }
  if (!completed) actions.append(writeButton("Supprimer", async () => {
    if (!window.confirm(`Supprimer « ${workout.title} » ?`)) return;
    try {
      await api(`/workouts/${workout.id}`, { method: "DELETE" });
      if (editingId === workout.id || completingId === workout.id) editor.hidden = true;
      await refresh();
      showStatus(status, "Séance supprimée.");
    } catch (error) {
      showStatus(status, error.message, true);
    }
  }));
  content.append(title, description, actions);
  li.append(date, content);
  return li;
}

async function loadPage(kind, append = false, generation = listGeneration) {
  const history = kind === "completed";
  const list = byId(history ? "history" : "planned");
  const more = byId(history ? "history-more" : "planned-more");
  const query = new URLSearchParams({ kind, limit: "8", offset: append ? pages[kind] : "0" });
  const page = await api(`/workouts?${query}`);
  if (generation !== listGeneration) return;
  if (!append) list.replaceChildren();
  for (const item of page.items) {
    list.append(renderWorkout(item, page.completed_plan_ids.includes(item.id)));
  }
  if (!list.children.length) {
    const empty = document.createElement("li");
    empty.className = "empty";
    empty.textContent = history
      ? "Ajoute ta première séance de musculation."
      : "Prépare ta prochaine séance avec le bouton Planifier.";
    list.append(empty);
  }
  pages[kind] = page.next_offset;
  more.hidden = page.next_offset === null;
}

async function refresh() {
  const generation = ++listGeneration;
  const [, , context] = await Promise.all([
    loadPage("completed", false, generation),
    loadPage("planned", false, generation),
    api(`/planning/context?today=${today()}`),
  ]);
  if (generation !== listGeneration) return;
  const count = context.session_count;
  const sets = context.exercises.reduce((sum, item) => sum + item.sets, 0);
  const minutes = Math.round(context.exercises.reduce((sum, item) => sum + item.duration_seconds, 0) / 60);
  byId("training-summary").textContent = count
    ? [`${count} séance${count > 1 ? "s" : ""}`, sets ? `${sets} séries` : "", minutes ? `${number.format(minutes)} min` : ""].filter(Boolean).join(" · ")
    : "Tes premières statistiques apparaîtront ici.";
}

function reportError(error) {
  showStatus(status, error.message, true);
}

function showJournal() {
  login.hidden = true;
  byId("training-content").hidden = false;
  byId("new-workout").hidden = false;
  byId("sign-out").hidden = mode !== "supabase";
  const draft = sessionStorage.getItem("sportvision-workout-draft");
  if (draft) {
    sessionStorage.removeItem("sportvision-workout-draft");
    openEditor("completed", JSON.parse(draft));
    showStatus(byId("editor-status"), "Vérifie les répétitions détectées et indique la charge si tu veux la noter.");
  }
  return refresh();
}

login.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = login.querySelector("button");
  button.disabled = true;
  try {
    const response = await api("/training/login", { method: "POST", data: Object.fromEntries(new FormData(login)) });
    token = response.access_token;
    sessionStorage.setItem("sportvision-training-token", token);
    login.reset();
    showStatus(status, "");
    await showJournal();
  } catch (error) {
    reportError(error);
  } finally {
    button.disabled = false;
  }
});
byId("sign-out").addEventListener("click", () => {
  editor.hidden = true;
  showStatus(status, "Session fermée dans cet onglet.");
  showLogin();
});

byId("new-workout").addEventListener("click", () => openEditor("completed"));
byId("new-plan").addEventListener("click", () => openEditor("planned"));
byId("close-editor").addEventListener("click", () => {
  editor.hidden = true;
  byId("new-workout").focus();
});
byId("add-entry").addEventListener("click", () => appendEntry()?.querySelector("select").focus());
for (const [buttonId, kind] of [["history-more", "completed"], ["planned-more", "planned"]]) {
  const button = byId(buttonId);
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await loadPage(kind, true);
    } catch (error) {
      reportError(error);
    } finally {
      button.disabled = false;
    }
  });
}

editor.addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = editor.querySelector('button[type="submit"]');
  button.disabled = true;
  const feedback = byId("editor-status");
  let saved = false;
  try {
    const data = {
      title: fields.title.value.trim(), day: fields.day.value,
      sport: "strength", kind: fields.kind.value, notes: fields.notes.value,
      entries: [...entries.querySelectorAll(".entry")].map(readEntry),
    };
    const path = completingId ? `/workouts/${completingId}/complete` : editingId ? `/workouts/${editingId}` : "/workouts";
    await api(path, { method: editingId ? "PUT" : "POST", data });
    saved = true;
    editor.hidden = true;
    showStatus(status, data.kind === "planned" ? "Séance planifiée." : "Séance enregistrée.");
    await refresh();
  } catch (error) {
    if (saved || editor.hidden || byId("training-content").hidden) reportError(error);
    else showStatus(feedback, error.message, true);
  } finally {
    button.disabled = false;
  }
});

try {
  const [storage, exercises] = await Promise.all([api("/training/storage"), api("/exercises")]);
  mode = storage.mode;
  catalog = exercises;
  renderCatalog();
  if (mode === "supabase" && !token) showLogin();
  else await showJournal();
} catch (error) {
  reportError(error);
}
