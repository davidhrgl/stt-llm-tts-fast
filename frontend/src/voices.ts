// Voces clonadas: llamadas a la API y lógica del formulario, sin DOM para poder probarla.

import type { CloningModel, ModelInfo } from "./catalog";

export interface Voice {
  id: string;
  name: string;
  transcript: string;
  duration_seconds: number;
  created_at: string;
  /** Id del modelo que la clona. */
  model: string;
}

export const MIN_SECS = 5;
export const MAX_SECS = 30;
/** Igual que en el backend: evita subir un archivo que va a rechazar. */
export const MAX_BYTES = 20 * 1024 * 1024;

/**
 * Textos para leer al grabar. Los números van en letras, como se dicen: así la transcripción
 * coincide con el audio. Hasta 310 caracteres, que son unos 25 s: el fragmento se corta a los 30.
 */
export const READING_TEXTS: { name: string; text: string }[] = [
  {
    name: "Paseo con números",
    text:
      "Hoy salí a caminar temprano porque quería ver el amanecer. El aire estaba fresco y las calles, " +
      "todavía vacías. Caminé tres kilómetros en cuarenta y cinco minutos. ¿Sabes qué fue lo mejor? Al " +
      "volver preparé café por veinte pesos, abrí la ventana y me senté a leer un rato, sin ninguna prisa.",
  },
  {
    name: "Fechas y cantidades",
    text:
      "La reunión es el martes dieciséis de julio, a las nueve y media. Somos veintisiete personas en el " +
      "piso once. El presupuesto subió un ocho por ciento: pasó de mil quinientos a mil seiscientos veinte " +
      "pesos. ¿Lo anotaste? Si tienes dudas, llama al cinco, cinco, cero, tres, siete, dos.",
  },
  {
    name: "Conversación animada",
    text:
      "¡No me lo vas a creer! Ayer llamó mi hermana y me dijo que se muda a Guadalajara. ¿Te imaginas? " +
      "Llevaba diez años diciendo que nunca se iría. Al principio me quedé en silencio, pero luego nos reímos " +
      "muchísimo. Bueno, ya veremos: primero tiene que encontrar casa, y eso no es nada fácil.",
  },
  {
    name: "Explicación tranquila",
    text:
      "Para preparar un buen chocolate, calienta medio litro de leche a fuego lento. Agrega cien gramos " +
      "de cacao y dos cucharadas de azúcar. Después, bate con paciencia durante seis minutos, hasta que " +
      "aparezca la espuma. Sírvelo enseguida, muy caliente, y acompáñalo con pan dulce.",
  },
];

/** Si el texto es uno de los propuestos y no algo que escribió el usuario. */
export const isReadingText = (text: string): boolean => READING_TEXTS.some((r) => r.text === text);

/** Sin procesar: la supresión de ruido y la ganancia automática alteran el timbre. */
export const RECORDING_CONSTRAINTS: MediaStreamConstraints = {
  audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 },
};

/** Pico por debajo del cual no llega nada del micrófono: hasta una sala callada da más. */
const DEAD_PEAK = 1e-4;
const PROBE_MS = 500;

export const isDead = (wave: Float32Array) => wave.every((x) => Math.abs(x) < DEAD_PEAK);

/** Escucha medio segundo y dice si el micrófono está mudo. */
async function deliversNothing(stream: MediaStream): Promise<boolean> {
  const context = new AudioContext();
  try {
    const analyser = context.createAnalyser();
    context.createMediaStreamSource(stream).connect(analyser);
    const wave = new Float32Array(analyser.fftSize);
    const end = performance.now() + PROBE_MS;
    while (performance.now() < end) {
      await new Promise((resolve) => setTimeout(resolve, 40));
      analyser.getFloatTimeDomainData(wave);
      if (!isDead(wave)) return false;
    }
    return context.state === "running"; // parado no mide nada: no se puede afirmar
  } finally {
    void context.close();
  }
}

/**
 * Micrófono para grabar. Safari puede entregar silencio al pedirlo sin procesar si la
 * página ya lo usó con cancelación de eco (en una conversación): entonces se pide normal.
 */
export async function openRecordingMic(): Promise<MediaStream> {
  const stream = await navigator.mediaDevices.getUserMedia(RECORDING_CONSTRAINTS);
  if (!(await deliversNothing(stream))) return stream;
  stream.getTracks().forEach((t) => t.stop());
  return navigator.mediaDevices.getUserMedia({ audio: true });
}

const CLONED = "voice-";
export const optionId = (voiceId: string) => `${CLONED}${voiceId}`;

/** Los TTS de serie; las voces clonadas también son opciones del catálogo. */
export const catalogVoices = (tts: ModelInfo[]): ModelInfo[] => tts.filter((o) => !o.id.startsWith(CLONED));

const LANGUAGE_NAMES: Record<string, string> = { es: "español", en: "inglés" };

/** «Español e inglés» */
export function languagesLabel(languages: string[]): string {
  const text = new Intl.ListFormat("es").format(languages.map((l) => LANGUAGE_NAMES[l] ?? l));
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export interface Draft {
  name: string;
  transcript: string;
  consent: boolean;
  audio: Blob | null;
  model: string;
}

/** Qué falta para poder crear la voz, o null si está completa. */
export function draftProblem(draft: Draft): string | null {
  if (!draft.audio) return "Graba o sube un fragmento";
  if (draft.audio.size > MAX_BYTES) return "El archivo es demasiado grande: máximo 20 MB";
  if (!draft.name.trim()) return "Ponle un nombre a la voz";
  if (!draft.consent) return "Confirma que es tu voz o que tienes permiso";
  return null;
}

/** Máximo de caracteres que admite el backend al generar audio. */
export const MAX_TEXT_CHARS = 1000;

/** Qué impide generar audio, o null si se puede. */
export function speechProblem(state: {
  voice: string;
  text: string;
  inSession: boolean;
  unavailable: string | null;
}): string | null {
  if (!state.voice) return "Elige una voz";
  if (state.unavailable) return `No se puede usar: ${state.unavailable}`;
  if (state.inSession) return "Termina la conversación para generar audio";
  if (!state.text.trim()) return "Escribe el texto que quieres escuchar";
  return null;
}

/** «Mi voz», «Hola a todos» → `mi-voz-hola-a-todos.wav` */
export function downloadName(voice: string, text: string): string {
  const words = `${voice} ${text}`
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .match(/[a-z0-9]+/g);
  return `${(words ?? ["audio"]).join("-").slice(0, 50).replace(/-$/, "")}.wav`;
}

export function formatClock(secs: number): string {
  const whole = Math.min(Math.floor(secs), MAX_SECS);
  return `0:${String(whole).padStart(2, "0")} / 0:${MAX_SECS}`;
}

export const modelName = (models: CloningModel[], id: string): string =>
  models.find((m) => m.id === id)?.name ?? `${id} (ya no está en el catálogo)`;

/** Lo que se dice bajo el selector: el motivo si no se puede usar, o su licencia. */
export function modelInfo(models: CloningModel[], id: string): { text: string; problem: boolean } {
  const model = models.find((m) => m.id === id);
  if (!model) return { text: "", problem: false };
  if (!model.available) return { text: `No se puede usar: ${model.reason ?? "no disponible"}`, problem: true };
  const only = models.length === 1 ? " · Es el único disponible por ahora" : "";
  return { text: `Licencia: ${model.license}${only}`, problem: false };
}

export function voiceDetail(voice: Voice): string {
  return `${voice.duration_seconds.toFixed(1).replace(".", ",")} s · «${voice.transcript}»`;
}

export function micErrorMessage(err: unknown): string {
  const name = err instanceof Error ? err.name : "";
  if (name === "NotAllowedError")
    return "El navegador no tiene permiso para usar el micrófono. Permítelo o sube un archivo.";
  if (name === "NotFoundError") return "No se encontró ningún micrófono. Conéctalo o sube un archivo.";
  return "No se pudo grabar con el micrófono. Puedes subir un archivo.";
}

// ------------------------------------------------------------------ API

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new Error("El backend no responde. ¿Está en marcha la API?");
  }
  if (response.ok) return response;
  const body = await response.json().catch(() => null);
  throw new Error(body?.detail?.message ?? `Error del backend (HTTP ${response.status})`);
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const listVoices = async (): Promise<Voice[]> => (await request("/voices")).json();

export async function createVoice(draft: Draft): Promise<Voice> {
  const form = new FormData();
  form.append("audio", draft.audio!);
  form.append("name", draft.name);
  form.append("transcript", draft.transcript);
  form.append("consent", String(draft.consent));
  if (draft.model) form.append("model", draft.model); // vacío: el modelo por defecto
  return (await request("/voices", { method: "POST", body: form })).json();
}

export const updateVoice = async (id: string, changes: { name: string; transcript: string; model?: string }): Promise<Voice> =>
  (await request(`/voices/${id}`, json("PATCH", changes))).json();

export async function deleteVoice(id: string): Promise<void> {
  await request(`/voices/${id}`, { method: "DELETE" });
}

/** `id` es el de la opción del catálogo, clonada o de serie. */
export async function generateSpeech(id: string, text: string, language: string): Promise<Blob> {
  const response = id.startsWith(CLONED)
    ? await request(`/voices/${id.slice(CLONED.length)}/speech`, json("POST", { text, language }))
    : await request("/speech", json("POST", { tts: id, text, language }));
  return response.blob();
}

export const referenceUrl = (id: string) => `/voices/${id}/reference`;
