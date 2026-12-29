import { PipecatClient } from "@pipecat-ai/client-js";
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
import { optionId } from "./voices";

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
let botLine: HTMLLIElement | null = null;
let botSpeaking = false;
let muted = false;
let generating = false; // el módulo de clonación está usando la GPU
const voiceMeter = new VoiceMeter();

// ------------------------------------------------------------------ estado general

function setStatus(next: Status) {
  status = next;
  ui.status.dataset.state = next;
  ui.status.textContent = STATUS_LABEL[next];
  document.body.dataset.session = next;
  if (next !== "ready") {
    botSpeaking = false;
    muted = false;
    endBotReply();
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
  setStatus("disconnected"); // también pone al día el módulo de clonación
}

/** Tras crear, editar o borrar una voz: actualiza solo los TTS y conserva lo elegido. */
async function reloadVoices() {
  const response = await fetch("/models");
  if (!response.ok) throw new Error(`No se pudo actualizar el catálogo (HTTP ${response.status})`);
  catalog = (await response.json()) as Catalog;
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
  ui.transcript.replaceChildren();
  ui.turns.replaceChildren();
  turns = [];
  botLine = null;
  renderSummary();
  tasks = [];
  ui.tasks.replaceChildren();
  ui.taskLive.textContent = "";
  renderTasks();
}

function addLine(role: "user" | "bot", text: string): HTMLLIElement {
  ui.transcript.querySelector(".vacio")?.remove();
  const li = document.createElement("li");
  li.className = role === "user" ? "yo" : "";
  li.textContent = text;
  ui.transcript.append(li);
  ui.transcript.scrollTop = ui.transcript.scrollHeight;
  return li;
}

function addBotText(text: string) {
  if (!botLine) botLine = addLine("bot", text.trim());
  else botLine.textContent = `${botLine.textContent} ${text.trim()}`;
  botLine.classList.add("respondiendo");
  ui.transcript.scrollTop = ui.transcript.scrollHeight;
}

/** Quita el cursor del mensaje que el agente estaba diciendo. */
function endBotReply() {
  ui.transcript.querySelector(".respondiendo")?.classList.remove("respondiendo");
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
  const li = addLine("bot", "");
  li.className = "grafico";
  const link = document.createElement("a");
  link.href = chart.url;
  link.target = "_blank";
  link.title = "Ver a tamaño completo";
  const image = document.createElement("img");
  image.alt = chart.alt;
  image.width = 1280;
  image.height = 768;
  image.onload = () => (ui.transcript.scrollTop = ui.transcript.scrollHeight);
  image.onerror = () => link.remove(); // quedan el título y la interpretación
  image.src = chart.url;
  link.append(image);
  const title = document.createElement("b");
  title.textContent = chart.title;
  const text = document.createElement("p");
  text.textContent = chart.interpretation;
  li.append(link, title, text);
}

// ------------------------------------------------------------------ métricas

function addTurn(turn: TurnMetrics) {
  turns.push(turn);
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
        botLine = null;
        endBotReply();
      },
      onUserStoppedSpeaking: () => {
        if (client === current) voiceMeter.userSpeaking = false;
      },
      onBotStartedSpeaking: () => {
        if (client !== current) return;
        botSpeaking = voiceMeter.agentSpeaking = true;
        renderVoice();
      },
      onBotStoppedSpeaking: () => {
        if (client !== current) return;
        botSpeaking = voiceMeter.agentSpeaking = false;
        endBotReply();
        renderVoice();
      },
      onUserTranscript: (data) => {
        if (client !== current) return;
        if (data.final && data.text.trim()) addLine("user", data.text.trim());
      },
      onBotOutput: (data) => {
        if (client !== current) return;
        if ((data.spoken_status ?? "new") === "new" && data.text.trim()) addBotText(data.text);
      },
      onServerMessage: (data) => {
        if (client !== current) return;
        if (isTurnMetrics(data)) addTurn(data);
        else if (isTask(data)) updateTask(data);
        else if (isTaskNotice(data)) {
          botLine = null; // lo que diga ahora no continúa su respuesta anterior
          endBotReply();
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
    const option = catalog?.tts.find((o) => o.id === optionId(id));
    return option && !option.available ? option.reason : null;
  },
  onChange: reloadVoices,
  onUse: (id) => {
    ui.selects.tts.value = optionId(id);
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
