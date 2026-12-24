// Textos que muestra la interfaz a partir del estado. Sin DOM, para probarlos con Vitest.

import { type GoalStatus, MEASURES, type TurnMetrics, summarize } from "./catalog";

export type Status = "disconnected" | "connecting" | "ready" | "error";

export const STATUS_LABEL: Record<Status, string> = {
  disconnected: "Desconectada",
  connecting: "Conectando…",
  ready: "Lista",
  error: "Error",
};

export const GOAL_LABEL: Record<GoalStatus, string> = {
  ok: "En meta",
  over: "Sobre meta",
  incomplete: "Incompleto",
};

/** Aviso sobre la banda: qué está pasando en la conversación. */
export function voiceNotice(status: Status, botSpeaking: boolean, muted: boolean): string {
  if (status === "connecting") return "Conectando…";
  if (status !== "ready") return "Sin sesión";
  if (botSpeaking) return "Agente hablando";
  return muted ? "Micrófono silenciado" : "Escuchando";
}

export function micLabel(status: Status, muted: boolean): string {
  if (status !== "ready") return "Micrófono desactivado: inicia una sesión";
  return muted ? "Activar micrófono" : "Silenciar micrófono";
}

export const formatMs = (v: number | null) => (v === null ? "–" : `${v} ms`);

/** Medianas en el orden de MEASURES, para las tarjetas y el pie de la tabla. */
export function summaryView(turns: TurnMetrics[]): { count: number; values: string[] } {
  const s = summarize(turns);
  return { count: s.count, values: MEASURES.map((m) => formatMs(s[m])) };
}

/** «Whisper small (faster-whisper, int8)» → «Whisper small». */
export const shortName = (name: string) => name.replace(/ \(.*/, "");
