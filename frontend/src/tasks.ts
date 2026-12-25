// Tareas de los subagentes: mensajes del backend y textos del panel. Sin DOM, para Vitest.

export type TaskState = "queued" | "working" | "ready" | "presented" | "error";

export interface TaskStep {
  label: string;
  state: "running" | "done";
  ms: number | null;
}

export interface TaskChart {
  url: string;
  title: string;
  alt: string;
  interpretation: string;
}

export interface Task {
  type: "task";
  id: string;
  title: string;
  state: TaskState;
  steps: TaskStep[];
  summary: string | null;
  error: string | null;
  chart: TaskChart | null;
}

const hasType = (data: unknown, type: string) =>
  typeof data === "object" && data !== null && (data as { type?: unknown }).type === type;

export const isTask = (data: unknown): data is Task => hasType(data, "task");

/** El agente va a contar un resultado por iniciativa propia. */
export const isTaskNotice = (data: unknown): boolean => hasType(data, "task-notice");

/** Sustituye la tarea si ya estaba; si es nueva, va la primera. */
export function upsert(tasks: Task[], task: Task): Task[] {
  return tasks.some((t) => t.id === task.id)
    ? tasks.map((t) => (t.id === task.id ? task : t))
    : [task, ...tasks];
}

export const isRunning = (task: Task) => task.state === "queued" || task.state === "working";

const STATE_LABEL: Record<TaskState, string> = {
  queued: "En cola",
  working: "Trabajando",
  ready: "Lista, espera una pausa",
  presented: "Presentada",
  error: "Con error",
};

/** Al terminar la sesión, lo que estaba a medias se detuvo y lo pendiente ya no se contará. */
export function stateLabel(task: Task, inSession: boolean): string {
  if (!inSession && isRunning(task)) return "Detenida";
  if (!inSession && task.state === "ready") return "Lista";
  return STATE_LABEL[task.state];
}

/** Texto del contador sobre la banda; vacío si no hay tareas en curso. */
export function runningLabel(tasks: Task[], inSession: boolean): string {
  const count = inSession ? tasks.filter(isRunning).length : 0;
  if (count === 0) return "";
  return count === 1 ? "1 tarea en curso" : `${count} tareas en curso`;
}

export const formatSecs = (ms: number | null) => (ms === null ? "" : `${(ms / 1000).toFixed(1).replace(".", ",")} s`);

/** «4 pasos · 9,3 s» */
export function stepsLabel(steps: TaskStep[]): string {
  const total = steps.reduce((sum, s) => sum + (s.ms ?? 0), 0);
  return `${steps.length} ${steps.length === 1 ? "paso" : "pasos"} · ${formatSecs(total)}`;
}

export function emptyLabel(llmSupportsTasks: boolean): string {
  return llmSupportsTasks
    ? "Pide datos de Recursos Humanos y un subagente los buscará mientras sigues hablando. Por ejemplo: «Analiza el ausentismo por departamento y hazme un gráfico»."
    : "El LLM elegido no admite tareas en segundo plano. Elige Qwen3 4B para usarlas.";
}
