// Módulo «Clonación»: clonar una voz, biblioteca de voces y generar audio con ellas.

import type { CloningModel } from "./catalog";
import {
  type Draft,
  type Voice,
  MAX_SECS,
  MAX_TEXT_CHARS,
  READING_TEXT,
  createVoice,
  deleteVoice,
  downloadName,
  draftProblem,
  formatClock,
  generateSpeech,
  listVoices,
  micErrorMessage,
  modelInfo,
  modelName,
  openRecordingMic,
  referenceUrl,
  speechProblem,
  updateVoice,
  voiceDetail,
} from "./voices";

interface Options {
  /** Por qué no se puede usar una voz (por ejemplo, falta el modelo), o null. */
  unavailable: (voiceId: string) => string | null;
  /** Tras crear, editar o borrar, para que el catálogo de «Voz» se ponga al día. */
  onChange: () => Promise<void>;
  /** «Usar en conversación». */
  onUse: (voiceId: string) => void;
  /** Mientras se genera, la GPU está ocupada: no conviene iniciar una conversación. */
  onBusy: (busy: boolean) => void;
}

export function initCloning({ unavailable, onChange, onUse, onBusy }: Options) {
  const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
  const root = $("modulo-clonacion");
  // Clonar
  const form = $<HTMLFormElement>("clone-form");
  const record = $<HTMLButtonElement>("clone-record");
  const clock = $("clone-clock");
  const file = $<HTMLInputElement>("clone-file");
  const player = $<HTMLAudioElement>("clone-player");
  const name = $<HTMLInputElement>("clone-name");
  const transcript = $<HTMLTextAreaElement>("clone-transcript");
  const consent = $<HTMLInputElement>("clone-consent");
  const create = $<HTMLButtonElement>("clone-create");
  const missing = $("clone-missing");
  const cloneMessage = $("clone-message");
  const cloneModel = $<HTMLSelectElement>("clone-model");
  const cloneModelInfo = $("clone-model-info");
  // Biblioteca
  const list = $<HTMLUListElement>("library-list");
  const empty = $("library-empty");
  const libraryMessage = $("library-message");
  // Generar
  const speechForm = $<HTMLFormElement>("speech-form");
  const speechVoice = $<HTMLSelectElement>("speech-voice");
  const speechLanguage = $<HTMLSelectElement>("speech-language");
  const speechText = $<HTMLTextAreaElement>("speech-text");
  const speechCount = $("speech-count");
  const speechCreate = $<HTMLButtonElement>("speech-create");
  const speechMissing = $("speech-missing");
  const speechModel = $("speech-model");
  const speechMessage = $("speech-message");
  const results = $<HTMLUListElement>("speech-results");

  let voices: Voice[] = [];
  let models: CloningModel[] = [];
  let audio: Blob | null = null;
  let recorder: MediaRecorder | null = null;
  let busy = false; // una operación cada vez
  let starting = false; // esperando el permiso del micrófono
  let inSession = false;

  $("clone-reading").textContent = READING_TEXT;
  speechText.maxLength = MAX_TEXT_CHARS;

  // ---------------------------------------------------------------- estado

  const draft = (): Draft => ({
    name: name.value, transcript: transcript.value, consent: consent.checked, audio, model: cloneModel.value,
  });

  function render() {
    const recording = recorder !== null;
    const problem = draftProblem(draft());
    record.textContent = recording ? "Detener" : audio ? "Grabar otra vez" : "Grabar";
    record.dataset.recording = String(recording);
    record.disabled = busy || starting;
    file.disabled = busy || recording || starting;
    create.disabled = busy || recording || problem !== null;
    missing.textContent = recording ? "" : (problem ?? "");

    cloneModel.disabled = busy || recording || models.length === 0;
    const info = modelInfo(models, cloneModel.value);
    cloneModelInfo.textContent = info.text;
    cloneModelInfo.classList.toggle("problema", info.problem);

    empty.hidden = voices.length > 0;
    list.hidden = voices.length === 0;
    list.querySelectorAll("button").forEach((b) => {
      b.disabled = busy || (b.dataset.use !== undefined && inSession);
    });

    const why = speechProblem({
      voice: speechVoice.value, text: speechText.value, inSession, unavailable: unavailable(speechVoice.value),
    });
    const speaker = voices.find((v) => v.id === speechVoice.value);
    speechModel.textContent = speaker && models.length ? `Modelo: ${modelName(models, speaker.model)}` : "";
    speechVoice.disabled = busy || voices.length === 0;
    speechLanguage.disabled = busy;
    speechCreate.disabled = busy || recording || why !== null;
    speechMissing.textContent = busy ? "" : (why ?? "");
    speechCount.textContent = `${speechText.value.length} / ${MAX_TEXT_CHARS}`;
  }

  function say(target: HTMLElement, text: string, isError = false) {
    target.textContent = text;
    target.classList.toggle("problema", isError);
  }

  /** Una operación cada vez; si falla, muestra el motivo y no toca lo escrito. */
  async function run(target: HTMLElement, text: string, action: () => Promise<string>) {
    if (busy) return;
    busy = true;
    for (const m of [cloneMessage, libraryMessage, speechMessage]) say(m, "");
    say(target, text);
    render();
    try {
      say(target, await action());
    } catch (err) {
      say(target, err instanceof Error ? err.message : String(err), true);
    }
    busy = false;
    render();
  }

  function modelOptions(chosen: string): HTMLOptionElement[] {
    const options = models.map((m) => new Option(m.name, m.id, m.id === chosen, m.id === chosen));
    // Una voz puede usar un modelo que ya se retiró: se ve cuál era, pero no se puede elegir.
    if (chosen && !models.some((m) => m.id === chosen)) {
      const removed = new Option(modelName(models, chosen), chosen, true, true);
      removed.disabled = true;
      options.push(removed);
    }
    return options;
  }

  async function refresh() {
    voices = await listVoices();
    list.replaceChildren(...voices.map(card));
    const chosen = speechVoice.value;
    speechVoice.querySelectorAll("option").forEach((o) => o.remove());
    speechVoice.append(...voices.map((v) => new Option(v.name, v.id)));
    if (voices.some((v) => v.id === chosen)) speechVoice.value = chosen;
    render(); // con la lista oculta no se podría enfocar nada en ella
  }

  // Un solo audio a la vez en todo el módulo.
  root.addEventListener(
    "play",
    (e) => root.querySelectorAll("audio").forEach((a) => a !== e.target && a.pause()),
    true,
  );
  const silence = () => root.querySelectorAll("audio").forEach((a) => a.pause());

  // ---------------------------------------------------------------- clonar

  function setAudio(blob: Blob | null) {
    if (player.src) URL.revokeObjectURL(player.src);
    audio = blob;
    player.hidden = blob === null;
    if (blob) player.src = URL.createObjectURL(blob);
    else player.removeAttribute("src");
    render();
  }

  async function startRecording() {
    silence();
    starting = true;
    say(cloneMessage, "");
    render();
    let stream: MediaStream;
    try {
      stream = await openRecordingMic();
    } catch (err) {
      say(cloneMessage, micErrorMessage(err), true);
      return;
    } finally {
      starting = false;
      render();
    }
    const release = () => stream.getTracks().forEach((t) => t.stop());
    if (root.hidden) return release(); // cambió de módulo mientras se pedía el permiso
    const chunks: Blob[] = [];
    const current = new MediaRecorder(stream);
    const began = performance.now();
    const timer = setInterval(() => {
      const secs = (performance.now() - began) / 1000;
      clock.textContent = formatClock(secs);
      if (secs >= MAX_SECS && current.state === "recording") current.stop();
    }, 100);
    current.ondataavailable = (e) => chunks.push(e.data);
    current.onstop = () => {
      clearInterval(timer);
      release();
      recorder = null;
      file.value = "";
      // El texto propuesto solo sustituye a un campo vacío: puede haberlo corregido.
      if (!transcript.value.trim()) transcript.value = READING_TEXT;
      setAudio(new Blob(chunks, { type: current.mimeType }));
    };
    recorder = current;
    clock.textContent = formatClock(0);
    current.start();
    render();
  }

  record.addEventListener("click", () => {
    if (recorder) recorder.stop();
    else void startRecording();
  });

  file.addEventListener("change", () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    // El texto de la grabación no vale para otro audio: vacío, lo transcribe el backend.
    if (transcript.value === READING_TEXT) transcript.value = "";
    clock.textContent = "";
    say(cloneMessage, "");
    setAudio(chosen);
  });

  form.addEventListener("input", render);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (recorder || draftProblem(draft())) return;
    const automatic = !transcript.value.trim();
    void run(cloneMessage, automatic ? "Transcribiendo y creando la voz…" : "Creando la voz…", async () => {
      const voice = await createVoice(draft());
      form.reset();
      clock.textContent = "";
      setAudio(null);
      await refresh();
      speechVoice.value = voice.id;
      await onChange();
      if (automatic) openEditor(voice.id);
      return automatic
        ? `«${voice.name}» está en tu biblioteca. Revisa su transcripción: si no coincide con el audio, la voz sale peor.`
        : `«${voice.name}» está en tu biblioteca y lista para generar audio.`;
    });
  });

  // ---------------------------------------------------------------- biblioteca

  function button(label: string, voice: Voice, action?: () => void): HTMLButtonElement {
    const el = document.createElement("button");
    el.type = action ? "button" : "submit";
    el.className = "secundario";
    el.textContent = label;
    el.setAttribute("aria-label", `${label}: ${voice.name}`);
    if (action) el.addEventListener("click", action);
    return el;
  }

  function field(label: string, control: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement): HTMLLabelElement {
    const el = document.createElement("label");
    const text = document.createElement("span");
    text.textContent = label;
    el.append(text, control);
    return el;
  }

  function card(voice: Voice): HTMLLIElement {
    const li = document.createElement("li");
    li.dataset.id = voice.id;
    const title = document.createElement("b");
    title.textContent = voice.name;
    const detail = document.createElement("small");
    detail.textContent = voiceDetail(voice);
    const engine = document.createElement("small");
    if (models.length) engine.textContent = `Modelo: ${modelName(models, voice.model)}`;
    const original = document.createElement("audio");
    original.controls = true;
    original.preload = "none";
    original.src = referenceUrl(voice.id);
    original.setAttribute("aria-label", `Fragmento original de ${voice.name}`);

    const use = button("Usar en conversación", voice, () => onUse(voice.id));
    use.dataset.use = "";
    const actions = document.createElement("div");
    actions.className = "acciones";
    actions.append(
      use,
      button("Editar", voice, () => openEditor(voice.id)),
      button("Borrar", voice, () => confirmDelete(li, voice)),
    );

    const editor = document.createElement("form");
    editor.hidden = true;
    const newName = document.createElement("input");
    newName.type = "text";
    newName.maxLength = 40;
    newName.value = voice.name;
    const text = document.createElement("textarea");
    text.rows = 3;
    text.maxLength = 1000;
    text.value = voice.transcript;
    const model = document.createElement("select");
    // Igual que en index.html: el botón es el que permite darle estilo.
    model.innerHTML = '<button type="button"><selectedcontent></selectedcontent></button>';
    model.append(...modelOptions(voice.model));
    editor.append(
      field("Nombre", newName), field("Lo que dice el audio", text), field("Modelo de clonación", model),
    );
    editor.append(button("Guardar", voice));
    editor.addEventListener("submit", (e) => {
      e.preventDefault();
      void run(libraryMessage, "Guardando…", async () => {
        await updateVoice(voice.id, {
          name: newName.value, transcript: text.value,
          // Sin cambios no se envía: el de una voz con un modelo retirado se rechazaría.
          model: model.value && model.value !== voice.model ? model.value : undefined,
        });
        await refresh();
        await onChange();
        return "Cambios guardados.";
      });
    });
    li.append(title, detail, engine, original, actions, editor);
    return li;
  }

  function openEditor(id: string) {
    const editor = list.querySelector<HTMLFormElement>(`[data-id="${id}"] form`);
    if (!editor) return;
    editor.hidden = !editor.hidden;
    if (!editor.hidden) editor.querySelector("textarea")!.focus();
  }

  function confirmDelete(li: HTMLLIElement, voice: Voice) {
    const actions = li.querySelector<HTMLDivElement>(".acciones")!;
    const before = [...actions.children] as HTMLElement[];
    const question = document.createElement("span");
    question.textContent = "¿Borrar la voz y su audio?";
    const cancel = button("Cancelar", voice, () => {
      actions.replaceChildren(...before);
      before[before.length - 1].focus();
    });
    const confirm = button("Sí, borrar", voice, () => {
      void run(libraryMessage, "Borrando…", async () => {
        await deleteVoice(voice.id);
        await refresh();
        await onChange();
        name.focus();
        return `«${voice.name}» está borrada.`;
      });
    });
    actions.replaceChildren(question, cancel, confirm);
    cancel.focus();
  }

  // ---------------------------------------------------------------- generar

  speechForm.addEventListener("input", render);
  speechForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const voice = voices.find((v) => v.id === speechVoice.value);
    if (!voice || speechCreate.disabled) return;
    const text = speechText.value.trim();
    onBusy(true);
    void run(speechMessage, "Generando el audio… Un texto corto tarda unos 10 segundos; uno largo, hasta un minuto.", async () => {
      const blob = await generateSpeech(voice.id, text, speechLanguage.value);
      const item = result(voice, text, blob);
      results.prepend(item);
      results.hidden = false;
      // Si el navegador bloquea el sonido automático, quedan los controles.
      if (!root.hidden) await item.querySelector("audio")!.play().catch(() => undefined);
      return "Audio listo.";
    }).finally(() => onBusy(false));
  });

  function result(voice: Voice, text: string, blob: Blob): HTMLLIElement {
    const url = URL.createObjectURL(blob);
    const li = document.createElement("li");
    const title = document.createElement("b");
    title.textContent = voice.name;
    const said = document.createElement("small");
    said.textContent = text;
    const sound = document.createElement("audio");
    sound.controls = true;
    sound.src = url;
    sound.setAttribute("aria-label", `Audio de ${voice.name}`);
    const download = document.createElement("a");
    download.className = "secundario";
    download.href = url;
    download.download = downloadName(voice.name, text);
    download.textContent = "Descargar";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "secundario";
    remove.textContent = "Quitar";
    remove.addEventListener("click", () => {
      sound.pause();
      li.remove();
      URL.revokeObjectURL(url);
      results.hidden = results.childElementCount === 0;
      speechText.focus();
    });
    const actions = document.createElement("div");
    actions.className = "acciones";
    actions.append(download, remove);
    li.append(title, said, sound, actions);
    return li;
  }

  render();
  void run(libraryMessage, "", async () => {
    await refresh();
    return "";
  });

  return {
    render,
    setSession(active: boolean) {
      inSession = active;
      render();
    },
    /** Modelos del catálogo; se conserva el elegido. */
    setModels(next: CloningModel[]) {
      if (JSON.stringify(next) === JSON.stringify(models)) return; // no cerrar lo que esté editando
      const chosen = models.length ? cloneModel.value : "";
      models = next;
      const id = models.some((m) => m.id === chosen) ? chosen : (models.find((m) => m.default)?.id ?? "");
      cloneModel.querySelectorAll("option").forEach((o) => o.remove());
      cloneModel.append(...modelOptions(id));
      list.replaceChildren(...voices.map(card));
      render();
    },
    /** Al salir del módulo no debe quedar nada sonando ni grabando. */
    leave() {
      recorder?.stop();
      silence();
    },
  };
}
