import { type BotOutputData, PipecatClient } from "@pipecat-ai/client-js";
import { SmallWebRTCTransport, WavMediaManager } from "@pipecat-ai/small-webrtc-transport";
import {
  CATEGORIES,
  type Catalog,
  type Category,
  type Selection,
  type TurnMetrics,
  MEASURES,
  defaultLanguage,
  defaultSelection,
  goalStatus,
  isTurnMetrics,
  optionsFor,
  selectionProblem,
} from "./catalog";
import { initCloning } from "./cloning";
import { FINAL_MS, PARTIAL_MS, SpeechWriter, TextWriter, join } from "./dictation";
import { initLatencyChart } from "./latency-chart";
import { startMobius } from "./mobius";
import { MODULES, type Module, moduleFrom } from "./modules";
import {
  type Task,
  emptyLabel,
  formatSecs,
  isRunning,
  isTask,
  isTaskNotice,
  runningLabel,
  stateLabel,
  stepsLabel,
  upsert,
} from "./tasks";
import { initTheme } from "./theme";
import {
  GOAL_LABEL,
  STATUS_LABEL,
  type Status,
  formatMs,
  micLabel,
  shortName,
  summaryView,
  voiceNotice,
} from "./view";
import { VoiceMeter } from "./voice-level";

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

const ui = {
  status: $<HTMLSpanElement>("status"),
  banner: $<HTMLDivElement>("banner"),
  language: $<HTMLSelectElement>("language"),
  selects: {
    stt: $<HTMLSelectElement>("stt"),
    llm: $<HTMLSelectElement>("llm"),
    tts: $<HTMLSelectElement>("tts"),
  } as Record<Category, HTMLSelectElement>,
  infos: {
    stt: $<HTMLElement>("stt-info"),
    llm: $<HTMLElement>("llm-info"),
    tts: $<HTMLElement>("tts-info"),
  } as Record<Category, HTMLElement>,
  toggle: $<HTMLButtonElement>("toggle"),
  active: $<HTMLParagraphElement>("active"),
  transcript: $<HTMLOListElement>("transcript"),
  chatLive: $<HTMLDivElement>("chat-live"),
  turns: $<HTMLTableSectionElement>("turns"),
  summary: $<HTMLTableRowElement>("summary"),
  summaryTitle: $<HTMLHeadingElement>("summary-title"),
  summaryCards: $<HTMLDivElement>("summary-cards"),
  notice: $<HTMLSpanElement>("notice"),
  mic: $<HTMLButtonElement>("mic"),
  audio: $<HTMLAudioElement>("bot-audio"),
  tasks: $<HTMLUListElement>("tasks"),
  taskEmpty: $<HTMLParagraphElement>("task-empty"),
  taskLive: $<HTMLParagraphElement>("task-live"),
  taskCount: $<HTMLParagraphElement>("task-count"),
};

let catalog: Catalog | null = null;
let client: PipecatClient | null = null;
let status: Status = "disconnected";
let turns: TurnMetrics[] = [];
let tasks: Task[] = [];
let botSpeaking = false;
let muted = false;
let generating = false; // el módulo de clonación está usando la GPU
const voiceMeter = new VoiceMeter();
const latencyChart = initLatencyChart($("latency-charts"), $("latency-live"), $("latency-empty"));

// ------------------------------------------------------------------ estado general

function setStatus(next: Status) {
  status = next;
  ui.status.dataset.state = next;
  ui.status.textContent = STATUS_LABEL[next];
  document.body.dataset.session = next;
  if (next !== "ready") {
    botSpeaking = false;
    muted = false;
    closeUserMessage();
    closeAgentMessage();
  }
  if (next === "disconnected" || next === "error") voiceMeter.stop();
  renderVoice();
  renderTasks();
  const inSession = next === "connecting" || next === "ready";
  ui.language.disabled = inSession || !catalog;
  for (const c of CATEGORIES) ui.selects[c].disabled = inSession || !catalog;
  cloning.setSession(inSession);
  ui.toggle.dataset.active = String(inSession);
  ui.toggle.textContent = inSession ? "Terminar" : "Iniciar conversación";
  updateToggle();
}

/** Aviso sobre la banda y botón de micrófono. */
function renderVoice() {
  ui.notice.textContent = voiceNotice(status, botSpeaking, muted);
  ui.mic.disabled = status !== "ready";
  ui.mic.setAttribute("aria-pressed", String(muted));
  ui.mic.title = micLabel(status, muted);
  ui.mic.setAttribute("aria-label", ui.mic.title);
  ui.mic.querySelector("use")!.setAttribute("href", muted ? "#i-mic-off" : "#i-mic");
}

function showError(message: string | null) {
  ui.banner.hidden = message === null;
  ui.banner.textContent = message ?? "";
}

function currentSelection(): Selection {
  return {
    language: ui.language.value,
    stt: ui.selects.stt.value,
    llm: ui.selects.llm.value,
    tts: ui.selects.tts.value,
  };
}

function updateToggle() {
  const inSession = status === "connecting" || status === "ready";
  const problem = catalog ? selectionProblem(catalog, currentSelection()) : { category: "stt", why: "" };
  ui.toggle.disabled = !inSession && (catalog === null || problem !== null || generating);
  ui.toggle.title = !inSession && generating ? "Espera a que termine de generarse el audio en Clonación" : "";
}

// ------------------------------------------------------------------ selectores

function fillSelect(select: HTMLSelectElement, options: { id: string; label: string; disabled: boolean }[]) {
  // Solo las opciones: el <button> del <select> es el que permite darle estilo.
  select.querySelectorAll("option").forEach((o) => o.remove());
  select.append(
    ...options.map((o) => {
      const el = document.createElement("option");
      el.value = o.id;
      el.textContent = o.label;
      el.disabled = o.disabled;
      return el;
    }),
  );
}

function renderInfo(category: Category) {
  if (!catalog) return;
  const model = catalog[category].find((m) => m.id === ui.selects[category].value);
  const view = optionsFor(catalog, category, ui.language.value).find((o) => o.id === model?.id);
  const info = ui.infos[category];
  info.classList.toggle("problema", Boolean(view?.why));
  info.textContent = view?.why ? `No se puede usar: ${view.why}` : model ? `Licencia: ${model.license}` : "";
  if (category === "llm" && model && !view?.why && !model.supports_tasks) info.textContent += " · No admite tareas";
  if (category === "stt" && model && !view?.why)
    info.textContent += model.supports_partials ? " · Escribe mientras hablas" : " · Escribe al terminar de hablar";
  if (category === "llm") renderTasks();
  if (view?.why) info.insertAdjacentHTML("afterbegin", '<svg class="ico" aria-hidden="true"><use href="#i-aviso" /></svg>');
}

/** Rellena los selectores de modelos para un idioma y elige sus valores por defecto. */
function applyLanguage(language: string) {
  if (!catalog) return;
  const defaults = defaultSelection(catalog, language);
  for (const c of CATEGORIES) {
    fillSelect(ui.selects[c], optionsFor(catalog, c, language));
    ui.selects[c].value = defaults[c];
    renderInfo(c);
  }
  updateToggle();
}

async function loadCatalog() {
  try {
    const response = await fetch("/models");
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    catalog = (await response.json()) as Catalog;
  } catch (err) {
    catalog = null;
    cloning.setCatalog([], []);
    showError(`No se pudo cargar el catálogo del backend (${String(err)}). ¿Está en marcha la API?`);
    setStatus("error");
    return;
  }
  showError(null);
  fillSelect(
    ui.language,
    catalog.languages.map((l) => ({ id: l.id, label: l.name, disabled: false })),
  );
  ui.language.value = defaultLanguage(catalog);
  applyLanguage(ui.language.value);
  cloning.setCatalog(catalog.cloning, catalog.tts);
  setStatus("disconnected"); // también pone al día el módulo de clonación
}

/** Tras crear, editar o borrar una voz: actualiza solo los TTS y conserva lo elegido. */
async function reloadVoices() {
  const response = await fetch("/models");
  if (!response.ok) throw new Error(`No se pudo actualizar el catálogo (HTTP ${response.status})`);
  catalog = (await response.json()) as Catalog;
  cloning.setCatalog(catalog.cloning, catalog.tts);
  const options = optionsFor(catalog, "tts", ui.language.value);
  const chosen = ui.selects.tts.value;
  const usable = options.some((o) => o.id === chosen && !o.disabled);
  fillSelect(ui.selects.tts, options);
  ui.selects.tts.value = usable ? chosen : defaultSelection(catalog, ui.language.value).tts;
  renderInfo("tts");
  updateToggle();
}

ui.language.addEventListener("change", () => applyLanguage(ui.language.value));
for (const c of CATEGORIES) {
  ui.selects[c].addEventListener("change", () => {
    renderInfo(c);
    updateToggle();
  });
}

// ------------------------------------------------------------------ conversación

function clearConversation() {
  closeUserMessage();
  closeAgentMessage();
  dropped.clear();
  ui.transcript.replaceChildren();
  ui.chatLive.replaceChildren();
  ui.turns.replaceChildren();
  turns = [];
  latencyChart.update(turns);
  renderSummary();
  tasks = [];
  ui.tasks.replaceChildren();
  ui.taskLive.textContent = "";
  renderTasks();
}

/** Cambia la conversación sin moverla si el usuario subió a releer. */
function keepScroll(change: () => void) {
  const box = ui.transcript;
  const atEnd = box.scrollHeight - box.scrollTop - box.clientHeight < 40;
  change();
  if (atEnd) box.scrollTop = box.scrollHeight;
}

function addLine(role: "user" | "bot"): HTMLLIElement {
  const li = document.createElement("li");
  li.className = role === "user" ? "yo" : "";
  keepScroll(() => {
    ui.transcript.querySelector(".vacio")?.remove();
    ui.transcript.append(li);
  });
  return li;
}

/** Línea que se escribe poco a poco: los lectores de pantalla la ignoran hasta que se completa. */
function addDictation(role: "user" | "bot"): HTMLLIElement {
  const li = addLine(role);
  li.classList.add("escribiendo");
  li.setAttribute("aria-hidden", "true");
  return li;
}

function endDictation(li: HTMLLIElement, text: string) {
  li.classList.remove("escribiendo", "escuchando");
  li.removeAttribute("aria-hidden");
  if (!text) li.remove();
  else keepScroll(() => (li.textContent = text));
}

/** Anuncia un mensaje completo, una sola vez. */
function announce(who: string, text: string) {
  if (!text) return;
  const p = document.createElement("p");
  p.textContent = `${who}: ${text}`;
  ui.chatLive.append(p);
  while (ui.chatLive.childElementCount > 4) ui.chatLive.firstElementChild!.remove();
}

const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");

let userMessage: { li: HTMLLIElement; writer: TextWriter; final: string } | null = null;
let silenceTimer = 0;

function openUserMessage() {
  clearTimeout(silenceTimer);
  if (userMessage?.final) closeUserMessage();
  if (userMessage) return;
  userMessage = { li: addDictation("user"), writer: new TextWriter(), final: "" };
  userMessage.li.classList.add("escuchando");
  keepScroll(() => (userMessage!.li.textContent = "Escuchando…"));
}

/** Se detectó voz, pero puede que no hubiera palabras. */
function discardUserMessageIfSilent() {
  clearTimeout(silenceTimer);
  silenceTimer = window.setTimeout(() => {
    if (userMessage && !userMessage.final) closeUserMessage();
  }, 5000);
}

/** Un turno puede traer varias transcripciones definitivas: van en el mismo mensaje. */
function addUserText(text: string, final: boolean) {
  if (!text.trim() || (!final && reducedMotion.matches)) return;
  if (!userMessage) {
    if (!final) return;
    openUserMessage(); // llegó tarde, con el agente ya hablando
  }
  const message = userMessage!;
  if (final) message.final = join(message.final, text);
  message.writer.set(
    final ? message.final : join(message.final, text),
    performance.now(),
    reducedMotion.matches ? 1 : final ? FINAL_MS : PARTIAL_MS,
  );
  startPainting();
}

/** Deja la transcripción definitiva; sin ella no hubo palabras y el mensaje se quita. */
function closeUserMessage() {
  clearTimeout(silenceTimer);
  if (!userMessage) return;
  endDictation(userMessage.li, userMessage.final);
  announce("Tú", userMessage.final);
  userMessage = null;
}

let agentMessage: { li: HTMLLIElement; writer: SpeechWriter; announced: number } | null = null;
let agentRate: number | undefined; // cada voz habla a su ritmo: se conserva entre mensajes
const dropped = new Set<number>(); // frases interrumpidas: sus avisos pueden llegar tarde

function addAgentText(data: BotOutputData) {
  const id = data.segment_id ?? -1;
  const status = data.spoken_status ?? "new";
  if (!data.text.trim() || dropped.has(id)) return;
  const now = performance.now();
  if (!agentMessage) agentMessage = { li: addDictation("bot"), writer: new SpeechWriter(agentRate), announced: 0 };
  const { writer } = agentMessage;
  writer.add(id, data.text, now, data.will_be_spoken !== false);
  if (status === "in-progress") writer.progress(id, data.spoken_progress?.accumulated_text ?? "", now);
  if (status === "completed") writer.complete(id, now);
  agentRate = writer.rate;
  startPainting();
}

/** Lo que quede sin decir no se muestra. */
function closeAgentMessage() {
  if (!agentMessage) return;
  const { li, writer, announced } = agentMessage;
  const now = performance.now();
  for (const id of writer.interrupt(now)) dropped.add(id);
  const text = writer.read(now);
  endDictation(li, text);
  announce("Agente", text.slice(announced).trim());
  agentMessage = null;
}

let painting = false;

function startPainting() {
  if (painting) return;
  painting = true;
  requestAnimationFrame(paint);
}

/** Un solo bucle para los dos mensajes, en marcha solo mientras quede algo por escribir. */
function paint() {
  const now = performance.now();
  const write = (li: HTMLLIElement, text: string) => {
    if (!text || li.textContent === text) return;
    li.classList.remove("escuchando");
    keepScroll(() => (li.textContent = text));
  };
  if (userMessage) write(userMessage.li, userMessage.writer.read(now));
  if (agentMessage) {
    const { li, writer } = agentMessage;
    const text = writer.read(now, reducedMotion.matches);
    write(li, text);
    const ended = !writer.pending && !botSpeaking;
    li.classList.toggle("escribiendo", !ended);
    if (ended) {
      // Sigue abierto: si solo fue una pausa de la voz, la respuesta continúa aquí.
      li.removeAttribute("aria-hidden");
      announce("Agente", text.slice(agentMessage.announced).trim());
      agentMessage.announced = text.length;
    }
  }
  painting = Boolean(userMessage?.writer.pending || agentMessage?.writer.pending);
  if (painting) requestAnimationFrame(paint);
}

// ------------------------------------------------------------------ tareas

function updateTask(task: Task) {
  const before = tasks.find((t) => t.id === task.id)?.state;
  tasks = upsert(tasks, task);
  renderTasks();
  if (task.state === before) return;
  // Solo los cambios de estado: anunciar cada paso sería demasiado.
  ui.taskLive.textContent = `${task.title}: ${stateLabel(task, true)}`;
  if (task.state === "presented" && task.chart) addChart(task);
}

function renderTasks() {
  const inSession = status === "ready";
  const count = runningLabel(tasks, inSession);
  ui.taskCount.hidden = count === "";
  ui.taskCount.querySelector("span")!.textContent = count;
  ui.tasks.hidden = tasks.length === 0;
  ui.taskEmpty.hidden = tasks.length > 0;
  const llm = catalog?.llm.find((m) => m.id === ui.selects.llm.value);
  ui.taskEmpty.textContent = emptyLabel(llm?.supports_tasks ?? true);
  for (const task of [...tasks].reverse()) {
    let card = ui.tasks.querySelector<HTMLLIElement>(`[data-id="${task.id}"]`);
    if (!card) {
      card = createTaskCard(task.id);
      ui.tasks.prepend(card);
    }
    fillTaskCard(card, task, inSession);
  }
}

/** La tarjeta se crea una vez y luego se rellena, para no reiniciar el giro del anillo. */
function createTaskCard(id: string): HTMLLIElement {
  const card = document.createElement("li");
  card.dataset.id = id;
  card.innerHTML = `
    <i class="anillo" aria-hidden="true"><svg class="ico"><use /></svg></i>
    <div>
      <p class="titulo"><b></b><span class="etiqueta"></span></p>
      <p class="resultado"></p>
      <details><summary></summary><ol></ol></details>
      <small>Datos de prueba</small>
    </div>`;
  return card;
}

function fillTaskCard(card: HTMLLIElement, task: Task, inSession: boolean) {
  const running = inSession && isRunning(task);
  const find = <T extends Element>(selector: string) => card.querySelector<T>(selector)!;
  const wasRunning = card.dataset.running === "true";
  card.dataset.state = task.state;
  card.dataset.running = String(running);
  const icon = task.state === "error" || (isRunning(task) && !running) ? "#i-aviso" : "#i-hecho";
  find(".anillo use").setAttribute("href", icon);
  find("b").textContent = task.title;
  find(".etiqueta").textContent = stateLabel(task, inSession);
  const result = find<HTMLElement>(".resultado");
  result.textContent = task.error ?? task.summary ?? "";
  result.hidden = result.textContent === "";
  const details = find<HTMLDetailsElement>("details");
  details.hidden = task.steps.length === 0;
  // Abiertos mientras trabaja; al terminar se pliegan una vez y ya decide el usuario.
  if (running !== wasRunning) details.open = running;
  find("summary").textContent = running ? "Pasos" : stepsLabel(task.steps);
  find("details ol").replaceChildren(
    ...task.steps.map((step) => {
      const li = document.createElement("li");
      li.dataset.state = step.state;
      const time = document.createElement("span");
      time.textContent = formatSecs(step.ms);
      li.append(step.label, time);
      return li;
    }),
  );
}

/** El gráfico entra en la conversación cuando el agente empieza a contarlo. */
function addChart(task: Task) {
  const chart = task.chart!;
  const li = addLine("bot");
  li.className = "grafico";
  const link = document.createElement("a");
  link.href = chart.url;
  link.target = "_blank";
  link.title = "Ver a tamaño completo";
  const image = document.createElement("img");
  image.alt = chart.alt;
  image.width = 1280;
  image.height = 768;
    image.onerror = () => link.remove(); // quedan el título y la interpretación
  image.src = chart.url;
  link.append(image);
  const title = document.createElement("b");
  title.textContent = chart.title;
  const text = document.createElement("p");
  text.textContent = chart.interpretation;
  keepScroll(() => li.append(link, title, text)); // la imagen ya reserva su alto
}

// ------------------------------------------------------------------ métricas

function addTurn(turn: TurnMetrics) {
  turns.push(turn);
  latencyChart.update(turns);
  const goal = goalStatus(turn);
  const row = document.createElement("tr");
  if (goal === "incomplete") row.className = "tenue";
  const number = document.createElement("th");
  number.scope = "row";
  number.textContent = String(turn.turn);
  const cells = MEASURES.map((m) => {
    const td = document.createElement("td");
    if (m !== "total_ms") {
      td.textContent = formatMs(turn[m]);
      return td;
    }
    if (goal !== "incomplete") {
      const total = document.createElement("b");
      total.textContent = formatMs(turn.total_ms);
      td.append(total);
    }
    const label = document.createElement("span");
    label.className = "etiqueta";
    label.dataset.goal = goal;
    label.textContent = GOAL_LABEL[goal];
    td.append(label);
    return td;
  });
  row.append(number, ...cells);
  row.title = `${turn.language} · ${turn.models.stt} · ${turn.models.llm} · ${turn.models.tts}`;
  ui.turns.append(row);
  renderSummary();
}

function renderSummary() {
  const { count, values } = summaryView(turns);
  const cells = ui.summary.querySelectorAll("td");
  const cards = ui.summaryCards.querySelectorAll("b");
  values.forEach((v, i) => (cells[i].textContent = cards[i].textContent = v));
  ui.summary.querySelector("th")!.textContent = `Mediana (${count})`;
  ui.summaryTitle.textContent = `Mediana de la sesión (${count})`;
}

// ------------------------------------------------------------------ sesión

async function micAvailable(): Promise<boolean> {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((t) => t.stop());
    return true;
  } catch {
    return false;
  }
}

async function start() {
  if (!catalog) return;
  const selection = currentSelection();
  showError(null);
  voiceMeter.start(); // aquí, mientras dura el clic: después el navegador lo bloquearía

  if (!(await micAvailable())) {
    showError("No hay acceso al micrófono. Permítelo en el navegador para conversar.");
    setStatus("error");
    return;
  }

  clearConversation();
  setStatus("connecting");
  ui.active.hidden = false;
  ui.active.textContent = `En uso: ${[ui.language, ui.selects.stt, ui.selects.llm, ui.selects.tts]
    .map((s) => shortName(s.selectedOptions[0].text))
    .join(" · ")}`;

  const current = new PipecatClient({
    // Sin `mediaManager`, el transporte usa DailyMediaManager, que descarga código de
    // los servidores de Daily al conectar (y falla sin internet). WavMediaManager toma
    // el micrófono con getUserMedia, todo local. El audio del agente lo reproduce el
    // <audio> de esta página (onTrackStarted), no el media manager.
    transport: new SmallWebRTCTransport({ mediaManager: new WavMediaManager() }),
    enableMic: true,
    enableCam: false,
    callbacks: {
      onTrackStarted: (track, participant) => {
        if (client !== current) return;
        if (track.kind !== "audio") return;
        if (participant?.local) {
          voiceMeter.listen("user", track); // solo se mide: no se reproduce
          return;
        }
        ui.audio.srcObject = new MediaStream([track]);
        voiceMeter.listen("agent", track);
      },
      onUserStartedSpeaking: () => {
        if (client !== current) return;
        voiceMeter.userSpeaking = true;
        closeAgentMessage();
        openUserMessage();
      },
      onUserStoppedSpeaking: () => {
        if (client !== current) return;
        voiceMeter.userSpeaking = false;
        discardUserMessageIfSilent();
      },
      onBotStartedSpeaking: () => {
        if (client !== current) return;
        botSpeaking = voiceMeter.agentSpeaking = true;
        closeUserMessage();
        renderVoice();
      },
      onBotStoppedSpeaking: () => {
        if (client !== current) return;
        botSpeaking = voiceMeter.agentSpeaking = false;
        agentMessage?.writer.silence(performance.now());
        startPainting(); // quita el cursor cuando termine de escribirse
        renderVoice();
      },
      onUserTranscript: (data) => {
        if (client !== current) return;
        addUserText(data.text, data.final);
      },
      onBotOutput: (data) => {
        if (client !== current) return;
        addAgentText(data);
      },
      onServerMessage: (data) => {
        if (client !== current) return;
        if (isTurnMetrics(data)) addTurn(data);
        else if (isTask(data)) updateTask(data);
        else if (isTaskNotice(data)) {
          closeAgentMessage(); // lo que diga ahora no continúa su respuesta anterior
        }
      },
      onDisconnected: () => {
        if (client !== current) return;
        client = null;
        ui.audio.srcObject = null;
        if (status !== "error") setStatus("disconnected");
        ui.active.hidden = true;
      },
    },
  });

  client = current;

  try {
    await withTimeout(
      current.connect({ webrtcRequestParams: { endpoint: "/session", requestData: { ...selection } } }),
      CONNECT_TIMEOUT_MS,
      "la conexión WebRTC no se completó a tiempo",
    );
    if (client === current) setStatus("ready");
  } catch (err) {
    if (client !== current) return;
    client = null;
    await current.disconnect().catch(() => undefined);
    ui.active.hidden = true;
    showError(`No se pudo iniciar la sesión: ${errorMessage(err)}`);
    setStatus("error");
  }
}

async function stop() {
  const current = client;
  client = null;
  await current?.disconnect();
  ui.audio.srcObject = null;
  ui.active.hidden = true;
  setStatus("disconnected");
}

// Igual que el plazo de Pipecat en el backend (connection_timeout_secs = 60).
const CONNECT_TIMEOUT_MS = 60_000;

function withTimeout<T>(promise: Promise<T>, ms: number, message: string): Promise<T> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(message)), ms);
    promise.then(
      (v) => {
        clearTimeout(timer);
        resolve(v);
      },
      (e) => {
        clearTimeout(timer);
        reject(e);
      },
    );
  });
}

function errorMessage(err: unknown): string {
  if (err instanceof Error) return err.message;
  if (typeof err === "object" && err !== null) return JSON.stringify(err);
  return String(err);
}

ui.toggle.addEventListener("click", () => {
  if (status === "connecting" || status === "ready") void stop();
  else void start();
});

ui.mic.addEventListener("click", () => {
  if (status !== "ready" || !client) return;
  muted = !muted;
  client.enableMic(!muted);
  renderVoice();
});

// ------------------------------------------------------------------ módulos

const cloning = initCloning({
  unavailable: (id) => {
    const option = catalog?.tts.find((o) => o.id === id);
    return option && !option.available ? option.reason : null;
  },
  onChange: reloadVoices,
  onUse: (id) => {
    const languages = catalog?.tts.find((o) => o.id === id)?.languages ?? [];
    if (languages.length && !languages.includes(ui.language.value)) {
      ui.language.value = languages[0]; // la voz inglesa de Piper no habla español
      applyLanguage(ui.language.value);
    }
    ui.selects.tts.value = id;
    renderInfo("tts");
    updateToggle();
    location.hash = "#voz";
    ui.selects.tts.focus();
  },
  onBusy: (busy) => {
    generating = busy;
    updateToggle();
  },
});

/** Solo cambia lo que se ve: la conversación en curso sigue. */
function showModule(module: Module) {
  document.documentElement.dataset.modulo = module;
  $("modulo-clonacion").hidden = module !== "clonacion";
  $("module-title").textContent = MODULES[module].title;
  $("module-subtitle").textContent = MODULES[module].subtitle;
  document.title = `ollinmind · ${MODULES[module].title}`;
  document.querySelectorAll("nav a").forEach((a) => {
    if (a.getAttribute("href") === `#${module}`) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  if (module !== "clonacion") cloning.leave();
  scrollTo(0, 0);
}

window.addEventListener("hashchange", () => showModule(moduleFrom(location.hash)));
showModule(moduleFrom(location.hash));
initTheme($<HTMLButtonElement>("theme"));
startMobius($<HTMLCanvasElement>("mobius"), (now) => voiceMeter.read(now));
renderVoice();
void loadCatalog();
