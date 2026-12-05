const RECORDING_LIMIT_MS = 60_000;
const MIME_TYPES = ["video/webm;codecs=vp8", "video/mp4", "video/webm"];

export function recordClip(stream, Recorder = globalThis.MediaRecorder, limitMs = RECORDING_LIMIT_MS) {
  const mimeType = MIME_TYPES.find((type) => Recorder.isTypeSupported(type));
  const options = { videoBitsPerSecond: 4_000_000 };
  if (mimeType) options.mimeType = mimeType;
  const recorder = new Recorder(stream, options);
  const chunks = [];
  let timer;

  const stop = () => {
    if (recorder.state === "recording") recorder.stop();
  };
  const finished = new Promise((resolve, reject) => {
    recorder.addEventListener("dataavailable", (event) => {
      if (event.data.size) chunks.push(event.data);
    });
    recorder.addEventListener("stop", () => {
      clearTimeout(timer);
      resolve(new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type }));
    }, { once: true });
    recorder.addEventListener("error", (event) => {
      clearTimeout(timer);
      reject(event.error ?? new Error("Échec de l’enregistrement vidéo."));
    }, { once: true });
    recorder.start();
    timer = setTimeout(stop, limitMs);
  });
  return { finished, stop };
}

export function mountCamera(onRecorded) {
  const openButton = document.getElementById("camera-open");
  const closeButton = document.getElementById("camera-close");
  const recordButton = document.getElementById("camera-record");
  const stopButton = document.getElementById("camera-stop");
  const preview = document.getElementById("camera-preview");
  const status = document.getElementById("camera-status");
  const panel = document.getElementById("camera");
  let stream;
  let recording;
  let generation = 0;
  let busy = false;

  function updateControls() {
    openButton.disabled = busy || Boolean(stream);
    openButton.setAttribute("aria-expanded", String(!panel.hidden));
    recordButton.disabled = busy || !stream || Boolean(recording);
    stopButton.disabled = !recording;
  }

  function close() {
    generation += 1;
    const activeRecording = recording;
    recording = undefined;
    activeRecording?.stop();
    stream?.getTracks().forEach((track) => track.stop());
    stream = undefined;
    preview.srcObject = null;
    panel.hidden = true;
    updateControls();
  }

  openButton.addEventListener("click", async () => {
    panel.hidden = false;
    updateControls();
    if (!navigator.mediaDevices?.getUserMedia || !globalThis.MediaRecorder) {
      status.textContent = "La capture webcam est indisponible ici. Tu peux toujours choisir un fichier.";
      return;
    }
    const request = ++generation;
    openButton.disabled = true;
    status.textContent = "Autorise la caméra dans le navigateur pour voir l’aperçu.";
    try {
      const feed = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      });
      if (request !== generation) {
        feed.getTracks().forEach((track) => track.stop());
        return;
      }
      stream = feed;
      preview.srcObject = feed;
      for (const track of feed.getVideoTracks()) {
        track.addEventListener("ended", close, { once: true });
      }
      status.textContent = "Place-toi de profil dans le cadre. La vidéo sera analysée après l’enregistrement.";
    } catch (error) {
      if (request !== generation) return;
      status.textContent = error.name === "NotAllowedError"
        ? "Accès à la caméra refusé. Tu peux toujours analyser un fichier."
        : "Caméra indisponible. Vérifie la connexion ou choisis un fichier.";
    }
    updateControls();
  });

  closeButton.addEventListener("click", close);
  stopButton.addEventListener("click", () => recording?.stop());
  recordButton.addEventListener("click", async () => {
    if (!stream || recording || busy) return;
    const request = generation;
    try {
      recording = recordClip(stream);
      status.textContent = "Enregistrement en cours · arrêt automatique après 60 s.";
      updateControls();
      const clip = await recording.finished;
      if (request !== generation) return;
      if (!clip.size) throw new Error("Empty recording");
      close();
      const extension = clip.type.includes("mp4") ? "mp4" : "webm";
      await onRecorded(new File([clip], `capture-webcam.${extension}`, { type: clip.type }));
    } catch {
      if (request !== generation) return;
      recording = undefined;
      status.textContent = "Aucun clip enregistré. Réessaie ou choisis un fichier.";
      updateControls();
    }
  });

  window.addEventListener("pagehide", close);
  return {
    setBusy(value) {
      busy = value;
      if (busy && !panel.hidden) close();
      else updateControls();
    },
  };
}
