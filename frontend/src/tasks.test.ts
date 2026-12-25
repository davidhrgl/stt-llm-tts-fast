import { describe, expect, it } from "vitest";
import { type Task, type TaskState, emptyLabel, isTask, isTaskNotice, runningLabel, stateLabel, stepsLabel, upsert } from "./tasks";

const task = (id: string, state: TaskState): Task => ({
  type: "task", id, title: id, state, steps: [], summary: null, error: null, chart: null,
});

describe("tareas", () => {
  it("reconoce solo sus mensajes", () => {
    expect(isTask(task("a", "queued"))).toBe(true);
    expect(isTask({ type: "turn-metrics" })).toBe(false);
    expect(isTask(null)).toBe(false);
    expect(isTaskNotice({ type: "task-notice", id: "a" })).toBe(true);
  });

  it("la más reciente va primero y un mensaje repetido no la duplica ni la mueve", () => {
    let tasks = upsert([], task("a", "queued"));
    tasks = upsert(tasks, task("b", "queued"));
    tasks = upsert(tasks, task("a", "working"));
    tasks = upsert(tasks, task("a", "working"));
    expect(tasks.map((t) => [t.id, t.state])).toEqual([["b", "queued"], ["a", "working"]]);
  });

  it("nombra los cinco estados", () => {
    const states: TaskState[] = ["queued", "working", "ready", "presented", "error"];
    expect(states.map((s) => stateLabel(task("a", s), true))).toEqual([
      "En cola", "Trabajando", "Lista, espera una pausa", "Presentada", "Con error",
    ]);
  });

  it("al terminar la sesión no queda nada trabajando", () => {
    expect(stateLabel(task("a", "working"), false)).toBe("Detenida");
    expect(stateLabel(task("a", "ready"), false)).toBe("Lista");
    expect(stateLabel(task("a", "presented"), false)).toBe("Presentada");
    expect(runningLabel([task("a", "working")], false)).toBe("");
  });

  it("cuenta solo las que están en curso", () => {
    expect(runningLabel([task("a", "ready")], true)).toBe("");
    expect(runningLabel([task("a", "working"), task("b", "presented")], true)).toBe("1 tarea en curso");
    expect(runningLabel([task("a", "working"), task("b", "queued")], true)).toBe("2 tareas en curso");
  });

  it("resume los pasos", () => {
    expect(stepsLabel([{ label: "x", state: "done", ms: 2140 }, { label: "y", state: "done", ms: 1000 }])).toBe("2 pasos · 3,1 s");
  });

  it("el panel vacío depende del modelo", () => {
    expect(emptyLabel(true)).toContain("ausentismo");
    expect(emptyLabel(false)).toContain("no admite tareas");
  });
});
