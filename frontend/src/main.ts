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
  summarize,
} from "./catalog";

type Status = "disconnected" | "connecting" | "ready" | "error";

const STATUS_LABEL: Record<Status, string> = {
  disconnected: "Desconectada",
  connecting: "Conectando…",
  ready: "Lista",
  error: "Error",
};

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
  audio: $<HTMLAudioElement>("bot-audio"),
};

let catalog: Catalog | null = null;
let client: PipecatClient | null = null;
let status: Status = "disconnected";
let turns: TurnMetrics[] = [];
let botLine: HTMLLIElement | null = null;

// ------------------------------------------------------------------ estado general

function setStatus(next: Status) {
  status = next;
  ui.status.dataset.state = next;
  ui.status.textContent = STATUS_LABEL[next];
  const inSession = next === "connecting" || next === "ready";
  ui.language.disabled = inSession || !catalog;
  for (const c of CATEGORIES) ui.selects[c].disabled = inSession || !catalog;
  ui.toggle.dataset.active = String(inSession);
  ui.toggle.textContent = inSession ? "Terminar" : "Iniciar conversación";
  updateToggle();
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
  ui.toggle.disabled = !inSession && (catalog === null || problem !== null);
}

// ------------------------------------------------------------------ selectores

function fillSelect(select: HTMLSelectElement, options: { id: string; label: string; disabled: boolean }[]) {
  select.replaceChildren(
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
  info.classList.toggle("problem", Boolean(view?.why));
  info.textContent = view?.why ? `No se puede usar: ${view.why}` : model ? `Licencia: ${model.license}` : "";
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
  ui.language.replaceChildren(
    ...catalog.languages.map((l) => {
      const el = document.createElement("option");
      el.value = l.id;
      el.textContent = l.name;
      return el;
    }),
  );
  ui.language.value = defaultLanguage(catalog);
  applyLanguage(ui.language.value);
  setStatus("disconnected");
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
}

function addLine(role: "user" | "bot", text: string): HTMLLIElement {
  ui.transcript.querySelector(".empty")?.remove();
  const li = document.createElement("li");
  li.className = role;
  li.textContent = text;
  ui.transcript.append(li);
  ui.transcript.scrollTop = ui.transcript.scrollHeight;
  return li;
}

function addBotText(text: string) {
  if (!botLine) botLine = addLine("bot", text.trim());
  else botLine.textContent = `${botLine.textContent} ${text.trim()}`;
  ui.transcript.scrollTop = ui.transcript.scrollHeight;
}

// ------------------------------------------------------------------ métricas

const fmt = (v: number | null) => (v === null ? "–" : `${v} ms`);

function addTurn(turn: TurnMetrics) {
  turns.push(turn);
  const row = document.createElement("tr");
  row.dataset.goal = goalStatus(turn);
  const cells = [
    String(turn.turn),
    ...MEASURES.map((m) => (m === "total_ms" && !turn.complete ? "incompleto" : fmt(turn[m]))),
  ];
  row.replaceChildren(
    ...cells.map((text, i) => {
      const td = document.createElement(i === 0 ? "th" : "td");
      td.textContent = text;
      if (i === cells.length - 1) td.className = "total";
      return td;
    }),
  );
  row.title = `${turn.language} · ${turn.models.stt} · ${turn.models.llm} · ${turn.models.tts}`;
  ui.turns.append(row);
  renderSummary();
}

function renderSummary() {
  const s = summarize(turns);
  const cells = ui.summary.querySelectorAll("td");
  MEASURES.forEach((m, i) => (cells[i].textContent = fmt(s[m])));
  ui.summary.querySelector("th")!.textContent = `Mediana (${s.count})`;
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

  if (!(await micAvailable())) {
    showError("No hay acceso al micrófono. Permítelo en el navegador para conversar.");
    setStatus("error");
    return;
  }

  clearConversation();
  setStatus("connecting");
  const languageName = catalog.languages.find((l) => l.id === selection.language)?.name ?? selection.language;
  ui.active.hidden = false;
  ui.active.textContent = `En uso: ${languageName} · ${selection.stt} · ${selection.llm} · ${selection.tts}`;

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
        if (!participant?.local && track.kind === "audio") {
          ui.audio.srcObject = new MediaStream([track]);
        }
      },
      onUserStartedSpeaking: () => {
        if (client !== current) return;
        botLine = null;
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

void loadCatalog();
