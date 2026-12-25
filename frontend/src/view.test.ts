import { describe, expect, it } from "vitest";
import { type TurnMetrics, goalStatus, summarize } from "./catalog";
import { resolveTheme } from "./theme";
import { GOAL_LABEL, type Status, micLabel, shortName, summaryView, voiceNotice } from "./view";

const turn = (total: number | null): TurnMetrics => ({
  type: "turn-metrics", delegated: false,
  turn: 1,
  complete: total !== null,
  language: "es",
  models: { stt: "a", llm: "b", tts: "c" },
  turn_detection_ms: 210,
  stt_ms: 240,
  llm_ttft_ms: total === null ? null : 180,
  tts_ttfb_ms: total === null ? null : 95,
  total_ms: total,
});

describe("tema", () => {
  it("sin elección guardada sigue al sistema", () => {
    expect(resolveTheme(null, true)).toBe("claro");
    expect(resolveTheme(null, false)).toBe("oscuro");
    expect(resolveTheme("otra-cosa", true)).toBe("claro");
  });

  it("la elección guardada manda", () => {
    expect(resolveTheme("oscuro", true)).toBe("oscuro");
    expect(resolveTheme("claro", false)).toBe("claro");
  });
});

describe("aviso de voz", () => {
  const flags = [
    [false, false],
    [false, true],
    [true, false],
    [true, true],
  ] as const;

  it("sin sesión lista no depende del agente ni del micrófono", () => {
    for (const [bot, muted] of flags) {
      expect(voiceNotice("disconnected", bot, muted)).toBe("Sin sesión");
      expect(voiceNotice("error", bot, muted)).toBe("Sin sesión");
      expect(voiceNotice("connecting", bot, muted)).toBe("Conectando…");
    }
  });

  it("con sesión lista: agente, luego silenciado, luego escuchando", () => {
    expect(voiceNotice("ready", false, false)).toBe("Escuchando");
    expect(voiceNotice("ready", false, true)).toBe("Micrófono silenciado");
    expect(voiceNotice("ready", true, false)).toBe("Agente hablando");
    expect(voiceNotice("ready", true, true)).toBe("Agente hablando");
  });

  it("el nombre del botón de micrófono dice qué hará", () => {
    for (const s of ["disconnected", "connecting", "error"] as Status[]) {
      expect(micLabel(s, false)).toContain("desactivado");
    }
    expect(micLabel("ready", false)).toBe("Silenciar micrófono");
    expect(micLabel("ready", true)).toBe("Activar micrófono");
  });
});

describe("métricas en pantalla", () => {
  it.each([
    [650, "En meta"],
    [800, "En meta"],
    [801, "Sobre meta"],
    [1200, "Sobre meta"],
    [null, "Incompleto"],
  ])("un turno de %s ms se etiqueta «%s»", (total, label) => {
    expect(GOAL_LABEL[goalStatus(turn(total))]).toBe(label);
  });

  it("las tarjetas muestran los valores de summarize()", () => {
    const turns = [turn(650), turn(690), turn(1200), turn(null)];
    const s = summarize(turns);
    expect(summaryView(turns)).toEqual({
      count: 3,
      values: [s.turn_detection_ms, s.stt_ms, s.llm_ttft_ms, s.tts_ttfb_ms, s.total_ms].map((v) => `${v} ms`),
    });
    expect(summaryView(turns).values.at(-1)).toBe("690 ms");
  });

  it("sin turnos completos muestra guiones", () => {
    expect(summaryView([turn(null)])).toEqual({ count: 0, values: ["–", "–", "–", "–", "–"] });
  });

  it("acorta el nombre del modelo", () => {
    expect(shortName("Whisper small (faster-whisper, int8)")).toBe("Whisper small");
    expect(shortName("Español")).toBe("Español");
  });
});
