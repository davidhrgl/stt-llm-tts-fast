// Lógica pura de la interfaz: catálogo, filtros por idioma y métricas.
// No toca el DOM para poder probarla con Vitest.

export type Category = "stt" | "llm" | "tts";
export const CATEGORIES: Category[] = ["stt", "llm", "tts"];

export interface LanguageInfo {
  id: string;
  name: string;
  default: boolean;
}

export interface ModelInfo {
  id: string;
  name: string;
  license: string;
  languages: string[];
  default_for: string[];
  available: boolean;
  reason: string | null;
  /** Solo en los LLM: si puede delegar en subagentes. */
  supports_tasks?: boolean;
  /** Solo en los STT: si puede mostrar el texto mientras se habla. */
  supports_partials?: boolean;
}

export interface CloningModel {
  id: string;
  name: string;
  license: string;
  languages: string[];
  default: boolean;
  available: boolean;
  reason: string | null;
}

export interface Catalog {
  languages: LanguageInfo[];
  defaults: Record<string, Record<Category, string>>;
  stt: ModelInfo[];
  llm: ModelInfo[];
  tts: ModelInfo[];
  cloning: CloningModel[];
}

export interface Selection {
  language: string;
  stt: string;
  llm: string;
  tts: string;
}

export interface OptionView {
  id: string;
  label: string;
  disabled: boolean;
  /** Por qué está deshabilitada, o null si se puede elegir. */
  why: string | null;
}

export function defaultLanguage(catalog: Catalog): string {
  return (catalog.languages.find((l) => l.default) ?? catalog.languages[0]).id;
}

/** Opciones de una categoría para un idioma: deshabilita las que no lo admiten o no están disponibles. */
export function optionsFor(catalog: Catalog, category: Category, language: string): OptionView[] {
  return catalog[category].map((m) => {
    let why: string | null = null;
    if (!m.languages.includes(language)) why = `no admite ${language}`;
    else if (!m.available) why = m.reason ?? "no disponible";
    return {
      id: m.id,
      label: why ? `${m.name} — ${why}` : m.name,
      disabled: why !== null,
      why,
    };
  });
}

/** Selección por defecto de un idioma (la que propone el backend). */
export function defaultSelection(catalog: Catalog, language: string): Selection {
  const d = catalog.defaults[language];
  return { language, stt: d.stt, llm: d.llm, tts: d.tts };
}

/** Si alguna opción elegida no se puede usar, devuelve la categoría y el motivo. */
export function selectionProblem(
  catalog: Catalog,
  selection: Selection,
): { category: Category; why: string } | null {
  for (const category of CATEGORIES) {
    const view = optionsFor(catalog, category, selection.language).find(
      (o) => o.id === selection[category],
    );
    if (!view) return { category, why: "opción desconocida" };
    if (view.disabled) return { category, why: view.why ?? "no disponible" };
  }
  return null;
}

// ------------------------------------------------------------------ métricas

export const GOAL_MS = 800;

export const MEASURES = [
  "turn_detection_ms",
  "stt_ms",
  "llm_ttft_ms",
  "tts_ttfb_ms",
  "total_ms",
] as const;
export type Measure = (typeof MEASURES)[number];

/** Objetivo de cada medida. Fin de turno y STT ocurren en paralelo: 350 + 150 + 300 = 800. */
export const GOALS: Record<Measure, number> = {
  turn_detection_ms: 350,
  stt_ms: 350,
  llm_ttft_ms: 150,
  tts_ttfb_ms: 300,
  total_ms: GOAL_MS,
};

export interface TurnMetrics {
  type: "turn-metrics";
  turn: number;
  complete: boolean;
  /** El turno creó una tarea: su primer audio es el aviso de inicio. */
  delegated: boolean;
  language: string;
  models: Record<Category, string>;
  turn_detection_ms: number | null;
  stt_ms: number | null;
  llm_ttft_ms: number | null;
  tts_ttfb_ms: number | null;
  total_ms: number | null;
}

export function isTurnMetrics(data: unknown): data is TurnMetrics {
  return typeof data === "object" && data !== null && (data as { type?: unknown }).type === "turn-metrics";
}

export type GoalStatus = "ok" | "over" | "incomplete";

export function goalStatus(turn: TurnMetrics): GoalStatus {
  if (!turn.complete || turn.total_ms === null) return "incomplete";
  return turn.total_ms <= GOAL_MS ? "ok" : "over";
}

export function median(values: number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : Math.round((sorted[mid - 1] + sorted[mid]) / 2);
}

/** Mediana de cada medida sobre los turnos completos. */
export function summarize(turns: TurnMetrics[]): Record<Measure, number | null> & { count: number } {
  const complete = turns.filter((t) => t.complete);
  const result = { count: complete.length } as Record<Measure, number | null> & { count: number };
  for (const m of MEASURES) {
    result[m] = median(complete.map((t) => t[m]).filter((v): v is number => v !== null));
  }
  return result;
}
