// Módulo «Clonación»: clonar una voz, biblioteca de voces y generar audio con ellas o con
// los TTS de serie. Cada voz se identifica por su opción del catálogo: `voice-…`, `piper-es`…

import type { CloningModel, ModelInfo } from "./catalog";
import {
  estimateSeconds, expectedLabel, learn, loadFactors, progress, remainingLabel, saveFactors,
} from "./speech-progress";
import {
  type Clip,
  type Draft,
  type Voice,
  MAX_SECS,
  MAX_TEXT_CHARS,
  READING_TEXTS,
  catalogVoices,
  clipProblem,
  clipsSummary,
  createVoice,
  deleteVoice,
  downloadName,
  draftProblem,
  fits,
  formatClock,
  generateSpeech,
  listVoices,
  micErrorMessage,
  modelInfo,
  modelName,
  nameClip,
  openRecordingMic,
  optionId,
  readSeconds,
  referenceUrl,
  speechProblem,
  updateVoice,
  voiceDetail,
} from "./voices";

interface Options {
  /** Por qué no se puede usar una voz (por ejemplo, falta el modelo), o null. */
  unavailable: (optionId: string) => string | null;
  /** Tras crear, editar o borrar, para que el catálogo de «Voz» se ponga al día. */
  onChange: () => Promise<void>;
  /** «Usar en conversación». */
  onUse: (optionId: string) => void;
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
  const readingChoice = $<HTMLSelectElement>("clone-reading-choice");
  const file = $<HTMLInputElement>("clone-file");
  const clipsBox = $<HTMLFieldSetElement>("clone-clips-box");
  const clipsList = $<HTMLUListElement>("clone-clips");
  const clipsTotal = $("clone-total");
  const name = $<HTMLInputElement>("clone-name");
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
  const speechProgress = $("speech-progress");
  const speechBar = $<HTMLProgressElement>("speech-bar");
  const speechLeft = $("speech-left");
  const results = $<HTMLUListElement>("speech-results");

  let voices: Voice[] = [];
  let models: CloningModel[] = [];
  let stock: ModelInfo[] = []; // TTS de serie
  let language = speechLanguage.value; // el que eligió el usuario, aunque la voz actual no lo hable
  let picked = ""; // voz elegida a propósito para generar; si no, la primera
  let clips: { clip: Clip; choice: HTMLInputElement }[] = []; // solo en la página: se pierden al recargar
  let clipNumber = 0;
  let recorder: MediaRecorder | null = null;
  let busy = false; // una operación cada vez
  let starting = false; // esperando el permiso del micrófono
  let inSession = false;
  let factors = loadFactors();

  readingChoice.append(...READING_TEXTS.map((r) => new Option(r.name)));
  const showReading = () => ($("clone-reading").textContent = READING_TEXTS[readingChoice.selectedIndex].text);
  showReading();
  speechText.maxLength = MAX_TEXT_CHARS;

  // ---------------------------------------------------------------- estado

  const draft = (): Draft => ({
    name: name.value, consent: consent.checked, model: cloneModel.value,
    clips: clips.filter((c) => c.choice.checked).map((c) => c.clip),
  });

  function render() {
    const recording = recorder !== null;
    const current = draft();
    const problem = draftProblem(current, clips.length);
    record.textContent = recording ? "Detener" : clips.length ? "Grabar otro" : "Grabar";
    record.dataset.recording = String(recording);
    record.disabled = busy || starting;
    file.disabled = busy || recording || starting;
    readingChoice.disabled = busy || recording || starting;
    clipsBox.hidden = clips.length === 0;
    clipsBox.disabled = busy;
    clipsTotal.textContent = clipsSummary(current.clips, clips.length);
    clipsTotal.classList.toggle("problema", !fits(current.clips));
    create.disabled = busy || recording || problem !== null;
    missing.textContent = recording ? "" : (problem ?? "");

    cloneModel.disabled = busy || recording || models.length === 0;
    const info = modelInfo(models, cloneModel.value);
    cloneModelInfo.textContent = info.text;
    cloneModelInfo.classList.toggle("problema", info.problem);

    empty.hidden = voices.length > 0;
    list.hidden = voices.length === 0;
    root.querySelectorAll<HTMLButtonElement>(".biblioteca button").forEach((b) => {
      b.disabled = busy || (b.dataset.use !== undefined && inSession);
    });

    const why = speechProblem({
      voice: speechVoice.value, text: speechText.value, inSession, unavailable: unavailable(speechVoice.value),
    });
    const cloned = voices.find((v) => optionId(v.id) === speechVoice.value);
    const stocked = stock.find((o) => o.id === speechVoice.value);
    speechModel.textContent = stocked
      ? `Licencia: ${stocked.license}`
      : cloned && models.length ? `Modelo: ${modelName(models, cloned.model)}` : "";
    limitLanguages(stocked?.languages ?? models.find((m) => m.id === cloned?.model)?.languages);
    speechVoice.disabled = busy || speechVoice.options.length === 0;
    speechLanguage.disabled = busy;
    speechCreate.disabled = busy || recording || why !== null;
    speechMissing.textContent = busy ? "" : (why ?? expectedLabel(expectedSeconds()));
    speechCount.textContent = `${speechText.value.length} / ${MAX_TEXT_CHARS}`;
  }

  /** Lo que tardará el audio con la voz y el texto actuales. */
  function expectedSeconds(): number {
    const cloned = voices.find((v) => optionId(v.id) === speechVoice.value);
    return estimateSeconds(speechVoice.value, speechText.value.trim().length, factors, cloned?.duration_seconds);
  }

  /** Barra de progreso hasta que termine `action`; si va bien, aprende de lo que tardó. */
  async function withProgress<T>(id: string, expected: number, action: () => Promise<T>): Promise<T> {
    const began = performance.now();
    const elapsed = () => (performance.now() - began) / 1000;
    const paint = () => {
      speechBar.value = progress(elapsed(), expected) * 100;
      speechLeft.textContent = remainingLabel(elapsed(), expected);
      speechProgress.hidden = elapsed() < 0.4; // que no parpadee con las voces más rápidas
    };
    const timer = setInterval(paint, 100);
    try {
      const value = await action();
      factors = learn(factors, id, expected, elapsed());
      saveFactors(factors);
      return value;
    } finally {
      clearInterval(timer);
      speechProgress.hidden = true;
    }
  }

  /** Piper habla un solo idioma: los demás no se pueden elegir. */
  function limitLanguages(languages?: string[]) {
    for (const o of speechLanguage.options) o.disabled = languages !== undefined && !languages.includes(o.value);
    speechLanguage.value = !languages || languages.includes(language) ? language : languages[0];
  }

  function fillSpeechVoices() {
    const group = (label: string, options: HTMLOptionElement[]) => {
      const el = document.createElement("optgroup");
      el.label = label;
      el.append(...options);
      return el;
    };
    speechVoice.querySelectorAll("optgroup").forEach((g) => g.remove());
    if (voices.length) speechVoice.append(group("Tus voces", voices.map((v) => new Option(v.name, optionId(v.id)))));
    if (stock.length) speechVoice.append(group("Voces del catálogo", stock.map((o) => new Option(o.name, o.id))));
    const options = [...speechVoice.options];
    if (!options.some((o) => o.value === picked)) picked = "";
    speechVoice.value = picked || (options[0]?.value ?? "");
  }

  /** «Generar audio» desde la biblioteca. */
  function pickSpeaker(id: string) {
    picked = speechVoice.value = id;
    render();
    speechText.focus();
    speechForm.scrollIntoView({ block: "center" });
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
    fillSpeechVoices();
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

  /** Añade el audio a la lista, elegido si sirve y cabe. Devuelve si sirve. */
  function addClip(clip: Clip): boolean {
    const problem = clipProblem(clip);
    const url = URL.createObjectURL(clip.audio);
    const li = document.createElement("li");
    const choice = document.createElement("input");
    choice.type = "checkbox";
    choice.checked = problem === null && fits([...draft().clips, clip]);
    const title = document.createElement("span");
    title.textContent = clip.title;
    const label = document.createElement("label");
    label.className = "casilla";
    label.append(choice, title);
    const detail = document.createElement("small");
    const length = clip.seconds === null ? "Duración desconocida" : `${Math.round(clip.seconds)} s`;
    detail.textContent = problem ? `${length} · ${problem}` : length;
    detail.classList.toggle("problema", problem !== null);
    const sound = document.createElement("audio");
    sound.controls = true;
    sound.src = url;
    sound.setAttribute("aria-label", clip.title);
    const text = document.createElement("textarea");
    text.rows = 3;
    text.maxLength = 1000;
    text.value = clip.transcript;
    text.placeholder = "Vacío: se transcribe solo y luego lo puedes corregir";
    text.addEventListener("input", () => (clip.transcript = text.value));
    const remove = button("Eliminar", { name: clip.title }, () => {
      sound.pause();
      URL.revokeObjectURL(url);
      li.remove();
      clips = clips.filter((c) => c.clip !== clip);
      say(cloneMessage, "");
      render();
      record.focus();
    });
    const actions = document.createElement("div");
    actions.className = "acciones";
    actions.append(remove);
    li.append(label, detail, sound, field("Lo que dice el audio", text), actions);
    clipsList.append(li);
    clips.push({ clip, choice });
    if (!problem && !choice.checked)
      say(cloneMessage, `«${clip.title}» no cabe con los que ya elegiste. Desmarca otro si lo prefieres.`);
    render();
    return problem === null;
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
    const reading = readingChoice.selectedIndex;
    const current = new MediaRecorder(stream);
    const began = performance.now();
    let cutOff = false;
    const timer = setInterval(() => {
      const secs = (performance.now() - began) / 1000;
      clock.textContent = formatClock(secs);
      if (secs >= MAX_SECS && current.state === "recording") {
        cutOff = true;
        current.stop();
      }
    }, 100);
    current.ondataavailable = (e) => chunks.push(e.data);
    current.onstop = () => {
      clearInterval(timer);
      release();
      recorder = null;
      clock.textContent = "";
      const { name: title, text } = READING_TEXTS[reading];
      const usable = addClip({
        title: `Grabación ${++clipNumber} · ${title}`,
        audio: new Blob(chunks, { type: current.mimeType }),
        transcript: text,
        seconds: (performance.now() - began) / 1000,
      });
      if (cutOff)
        say(cloneMessage, `La grabación se detuvo a los ${MAX_SECS} segundos. Quita de su texto lo que no llegaste a leer.`);
      if (!usable) return;
      readingChoice.selectedIndex = (reading + 1) % READING_TEXTS.length; // para grabar otro
      showReading();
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

  file.addEventListener("change", async () => {
    const chosen = [...(file.files ?? [])];
    file.value = "";
    say(cloneMessage, "");
    for (const audio of chosen) {
      const seconds = await readSeconds(audio);
      addClip({ title: `Archivo ${++clipNumber} · ${audio.name}`, audio, transcript: "", seconds });
    }
  });

  readingChoice.addEventListener("change", showReading);
  form.addEventListener("input", render);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const sent = draft();
    if (recorder || draftProblem(sent)) return;
    const automatic = sent.clips.some((c) => !c.transcript.trim());
    void run(cloneMessage, automatic ? "Transcribiendo y creando la voz…" : "Creando la voz…", async () => {
      const voice = await createVoice(sent).catch((err: Error) => {
        throw new Error(nameClip(err.message, sent.clips));
      });
      // Los audios se quedan, para probar otra combinación.
      name.value = "";
      consent.checked = false;
      picked = optionId(voice.id);
      await refresh();
      await onChange();
      if (automatic) openEditor(voice.id);
      return automatic
        ? `«${voice.name}» está en tu biblioteca. Revisa su transcripción: si no coincide con el audio, la voz sale peor.`
        : `«${voice.name}» está en tu biblioteca y lista para generar audio.`;
    });
  });

  // ---------------------------------------------------------------- biblioteca

  function button(label: string, voice: { name: string }, action?: () => void): HTMLButtonElement {
    const el = document.createElement("button");
    el.type = action ? "button" : "submit";
    // «Contorno», salvo lo principal de cada ficha; los que envían un formulario van rellenos.
    el.className = action ? "contorno" : "secundario";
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

    const generate = button("Generar audio", voice, () => pickSpeaker(optionId(voice.id)));
    generate.className = "secundario";
    const use = button("Usar en conversación", voice, () => onUse(optionId(voice.id)));
    use.dataset.use = "";
    const actions = document.createElement("div");
    actions.className = "acciones";
    actions.append(
      generate,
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
    confirm.className = "secundario";
    actions.replaceChildren(question, cancel, confirm);
    cancel.focus();
  }

  // ---------------------------------------------------------------- generar

  speechLanguage.addEventListener("input", () => (language = speechLanguage.value));
  speechVoice.addEventListener("change", () => {
    picked = speechVoice.value;
    render();
  });
  speechForm.addEventListener("input", render);
  speechForm.addEventListener("submit", (e) => {
    e.preventDefault();
    if (speechCreate.disabled) return;
    const id = speechVoice.value;
    const voice = speechVoice.selectedOptions[0].text;
    const expected = expectedSeconds();
    const text = speechText.value.trim();
    onBusy(true);
    void run(speechMessage, "Generando el audio…", async () => {
      const blob = await withProgress(id, expected, () => generateSpeech(id, text, speechLanguage.value));
      const item = result(voice, text, blob);
      results.prepend(item);
      results.hidden = false;
      // Si el navegador bloquea el sonido automático, quedan los controles.
      if (!root.hidden) await item.querySelector("audio")!.play().catch(() => undefined);
      return "Audio listo.";
    }).finally(() => onBusy(false));
  });

  function result(voice: string, text: string, blob: Blob): HTMLLIElement {
    const url = URL.createObjectURL(blob);
    const li = document.createElement("li");
    const title = document.createElement("b");
    title.textContent = voice;
    const said = document.createElement("small");
    said.textContent = text;
    const sound = document.createElement("audio");
    sound.controls = true;
    sound.src = url;
    sound.setAttribute("aria-label", `Audio de ${voice}`);
    const download = document.createElement("a");
    download.className = "secundario";
    download.href = url;
    download.download = downloadName(voice, text);
    download.textContent = "Descargar";
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "contorno";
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
    /** Modelos de clonación y TTS del catálogo; se conserva lo elegido. */
    setCatalog(next: CloningModel[], tts: ModelInfo[]) {
      stock = catalogVoices(tts);
      fillSpeechVoices();
      render();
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
