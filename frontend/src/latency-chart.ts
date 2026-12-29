// Gráficas de latencia por turno: una por medida, con su línea objetivo.

import { GOALS, MEASURES, type Measure, type TurnMetrics } from "./catalog";
import { formatMs } from "./view";

/** Turnos visibles; la tabla los conserva todos. */
export const VISIBLE_TURNS = 20;

export const MEASURE_LABEL: Record<Measure, string> = {
  turn_detection_ms: "Fin de turno",
  stt_ms: "STT",
  llm_ttft_ms: "LLM 1er token",
  tts_ttfb_ms: "TTS 1er audio",
  total_ms: "Total",
};

export interface Bar {
  turn: number;
  value: number | null;
  /** Altura en % de la gráfica. */
  height: number;
  over: boolean;
}

/** Escala desde cero, con sitio para el doble del objetivo o para el valor más alto. */
export function chartView(turns: TurnMetrics[], measure: Measure): { goalAt: number; bars: Bar[] } {
  const goal = GOALS[measure];
  const shown = turns.slice(-VISIBLE_TURNS);
  const top = Math.max(goal * 2, ...shown.map((t) => t[measure] ?? 0));
  return {
    goalAt: (goal / top) * 100,
    bars: shown.map((t) => {
      const value = t[measure];
      return { turn: t.turn, value, height: ((value ?? 0) / top) * 100, over: value !== null && value > goal };
    }),
  };
}

export function goalText(value: number | null, goal: number): string {
  if (value === null) return "sin dato en este turno";
  const diff = value - goal;
  if (diff === 0) return "justo en el objetivo";
  return diff > 0 ? `${diff} ms sobre el objetivo` : `${-diff} ms por debajo del objetivo`;
}

export function initLatencyChart(root: HTMLElement, live: HTMLElement, empty: HTMLElement) {
  let turns: TurnMetrics[] = [];
  let selected: number | null = null; // número de turno

  const charts = MEASURES.map((measure) => {
    const figure = document.createElement("figure");
    figure.innerHTML = `
      <figcaption><span></span><b>–</b><small></small></figcaption>
      <div class="lienzo"><div class="barras"></div><i class="objetivo"></i></div>
      <p class="eje" aria-hidden="true"></p>`;
    const find = <T extends HTMLElement>(s: string) => figure.querySelector<T>(s)!;
    find("figcaption span").textContent = MEASURE_LABEL[measure];
    const plot = find(".lienzo");
    plot.addEventListener("pointermove", (e) => {
      const box = plot.getBoundingClientRect();
      const slot = Math.floor(((e.clientX - box.left) / box.width) * VISIBLE_TURNS);
      select(turns.slice(-VISIBLE_TURNS)[slot]?.turn ?? null);
    });
    plot.addEventListener("pointerleave", () => select(null));
    root.append(figure);
    return {
      measure, value: find("b"), detail: find("small"), bars: find(".barras"),
      goal: find(".objetivo"), axis: find(".eje"),
    };
  });

  function select(turn: number | null) {
    if (turn === selected) return;
    selected = turn;
    render();
  }

  function render() {
    empty.hidden = turns.length > 0;
    const shown = turns.slice(-VISIBLE_TURNS);
    const current = shown.find((t) => t.turn === selected);
    for (const c of charts) {
      const goal = GOALS[c.measure];
      const { bars, goalAt } = chartView(turns, c.measure);
      c.goal.style.bottom = `${goalAt}%`;
      // Cada barra se crea una vez: al llegar un turno, las demás solo se mueven.
      const alive = new Set(bars.map((b) => String(b.turn)));
      for (const el of [...c.bars.children] as HTMLElement[]) if (!alive.has(el.dataset.turn!)) el.remove();
      bars.forEach((bar, i) => {
        let el = c.bars.children[i] as HTMLElement | undefined;
        if (!el) {
          el = document.createElement("i");
          el.dataset.turn = String(bar.turn);
          c.bars.append(el);
        }
        el.style.height = `${bar.height}%`;
        el.dataset.over = String(bar.over);
        el.dataset.selected = String(bar.turn === selected);
      });
      const turn = current ?? shown[shown.length - 1];
      c.value.textContent = turn ? formatMs(turn[c.measure]) : "–";
      c.detail.textContent = current
        ? `Turno ${current.turn}: ${goalText(current[c.measure], goal)}`
        : `objetivo ≤ ${goal} ms`;
      const [first, last] = [shown[0]?.turn, shown[shown.length - 1]?.turn];
      c.axis.textContent = !shown.length ? "" : first === last ? `Turno ${first}` : `Turnos ${first}–${last}`;
    }
  }

  // Una sola parada del tabulador para las cinco: las flechas recorren los turnos.
  root.addEventListener("keydown", (e) => {
    const shown = turns.slice(-VISIBLE_TURNS);
    if (!shown.length) return;
    const at = shown.findIndex((t) => t.turn === selected);
    const last = shown.length - 1;
    const next = {
      ArrowLeft: at < 0 ? last : Math.max(0, at - 1),
      ArrowRight: at < 0 ? last : Math.min(last, at + 1),
      Home: 0,
      End: last,
    }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    select(shown[next].turn);
    live.textContent = `Turno ${shown[next].turn}. ${MEASURES.map(
      (m) => `${MEASURE_LABEL[m]}: ${shown[next][m] === null ? "" : `${formatMs(shown[next][m])}, `}${goalText(shown[next][m], GOALS[m])}`,
    ).join(". ")}`;
  });
  root.addEventListener("blur", () => select(null));

  render();
  return {
    update(next: TurnMetrics[]) {
      turns = next;
      if (!turns.length) selected = null;
      render();
    },
  };
}
