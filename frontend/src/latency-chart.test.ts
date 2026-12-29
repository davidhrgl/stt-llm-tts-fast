import { describe, expect, it } from "vitest";
import { GOALS, GOAL_MS, type TurnMetrics } from "./catalog";
import { VISIBLE_TURNS, chartView, goalText } from "./latency-chart";

const turn = (n: number, stt: number | null): TurnMetrics => ({
  type: "turn-metrics", delegated: false, turn: n, complete: stt !== null, language: "es",
  models: { stt: "a", llm: "b", tts: "c" },
  turn_detection_ms: 300, stt_ms: stt, llm_ttft_ms: 100, tts_ttfb_ms: 200, total_ms: 700,
});

it("los objetivos de cada medida cuadran con la meta total", () => {
  const start = Math.max(GOALS.turn_detection_ms, GOALS.stt_ms); // ocurren en paralelo
  expect(start + GOALS.llm_ttft_ms + GOALS.tts_ttfb_ms).toBe(GOAL_MS);
  expect(GOALS.total_ms).toBe(GOAL_MS);
});

describe("gráfica de una medida", () => {
  it("sin turnos muestra solo el objetivo, a media altura", () => {
    expect(chartView([], "stt_ms")).toEqual({ goalAt: 50, bars: [] });
  });

  it("distingue los turnos sobre el objetivo; el límite cuenta como en meta", () => {
    const { bars } = chartView([turn(1, 330), turn(2, 350), turn(3, 890)], "stt_ms");
    expect(bars.map((b) => b.over)).toEqual([false, false, true]);
  });

  it("un valor extremo cabe y el objetivo sigue visible", () => {
    const { bars, goalAt } = chartView([turn(1, 330), turn(2, 7000)], "stt_ms");
    expect(bars[1].height).toBe(100);
    expect(goalAt).toBe(5);
  });

  it("una medida que no ocurrió queda como hueco", () => {
    const [bar] = chartView([turn(1, null)], "stt_ms").bars;
    expect(bar).toEqual({ turn: 1, value: null, height: 0, over: false });
  });

  it("muestra los últimos 20 turnos", () => {
    const { bars } = chartView(Array.from({ length: 25 }, (_, i) => turn(i + 1, 300)), "stt_ms");
    expect(bars).toHaveLength(VISIBLE_TURNS);
    expect([bars[0].turn, bars[19].turn]).toEqual([6, 25]);
  });
});

it("explica la diferencia con el objetivo", () => {
  expect(goalText(890, 350)).toBe("540 ms sobre el objetivo");
  expect(goalText(330, 350)).toBe("20 ms por debajo del objetivo");
  expect(goalText(350, 350)).toBe("justo en el objetivo");
  expect(goalText(null, 350)).toBe("sin dato en este turno");
});
