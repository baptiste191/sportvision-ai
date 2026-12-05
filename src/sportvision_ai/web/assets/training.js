const byId = (id) => document.getElementById(id);
const editor = byId("workout-editor");
const fields = editor.elements;
const entries = byId("workout-entries");
const login = byId("training-login");
const status = byId("training-status");
const sportFilter = byId("sport-filter");
const pages = { completed: null, planned: null };
const sportNames = { strength: "Musculation", running: "Course", tennis: "Tennis", other: "Autre" };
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
  for (const [field, value] of Object.entries({
    exercise: values.exercise, reps: values.reps, load_kg: values.load_kg,
    minutes: values.duration_seconds == null ? null : values.duration_seconds / 60,
    kilometers: values.distance_m == null ? null : values.distance_m / 1000,
    effort: values.effort,
  })) row.querySelector(`[name="${field}"]`).value = value ?? "";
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
  fields.sport.value = workout?.sport ?? "strength";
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
  const numeric = (name) => input(name).value === "" ? null : input(name).valueAsNumber;
  const minutes = numeric("minutes");
  const distance = numeric("kilometers");
  const entry = {
    exercise: input("exercise").value.trim(),
    reps: numeric("reps"), load_kg: numeric("load_kg"), effort: numeric("effort"),
    duration_seconds: minutes === null ? null : Math.round(minutes * 60),
    distance_m: distance === null ? null : Math.round(distance * 1000),
  };
  if (!entry.exercise || (entry.reps === null && entry.duration_seconds === null && entry.distance_m === null)) {
    throw new Error("Chaque ligne doit avoir un mouvement et des répétitions, une durée ou une distance.");
  }
  if (entry.load_kg !== null && entry.reps === null) throw new Error("Indique les répétitions pour chaque charge saisie.");
  return entry;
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
  const names = [...new Set(workout.entries.map(({ exercise }) => exercise))];
  description.textContent = [sportNames[workout.sport], ...names, completed ? "Réalisée" : ""].filter(Boolean).join(" · ");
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
  if (history && sportFilter.value) query.set("sport", sportFilter.value);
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
      ? "Aucune séance à afficher. Ajoute une séance ou change le filtre."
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
byId("add-entry").addEventListener("click", () => appendEntry()?.querySelector("input").focus());
sportFilter.addEventListener("change", () => { void refresh().catch(reportError); });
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
      sport: fields.sport.value, kind: fields.kind.value, notes: fields.notes.value,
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
  ({ mode } = await api("/training/storage"));
  if (mode === "supabase" && !token) showLogin();
  else await showJournal();
} catch (error) {
  reportError(error);
}
