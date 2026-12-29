import { describe, expect, it } from "vitest";
import {
  type Catalog,
  type TurnMetrics,
  defaultLanguage,
  defaultSelection,
  goalStatus,
  median,
  optionsFor,
  selectionProblem,
  summarize,
} from "./catalog";

const model = (id: string, languages: string[], extra: Partial<Catalog["stt"][number]> = {}) => ({
  id,
  name: id,
  license: "MIT",
  languages,
  default_for: [],
  available: true,
  reason: null,
  ...extra,
});

const catalog: Catalog = {
  languages: [
    { id: "es", name: "Español", default: true },
    { id: "en", name: "English", default: false },
  ],
  defaults: {
    es: { stt: "whisper-small", llm: "qwen3-1.7b", tts: "piper-es" },
    en: { stt: "whisper-small", llm: "qwen3-1.7b", tts: "piper-en" },
  },
  cloning: [],
  stt: [model("whisper-small", ["es", "en"])],
  llm: [
    model("qwen3-1.7b", ["es", "en"]),
    model("qwen3-4b", ["es", "en"], { available: false, reason: "Ollama no responde" }),
  ],
  tts: [model("piper-es", ["es"]), model("piper-en", ["en"])],
};

describe("filtrado por idioma", () => {
  it("español es el idioma por defecto", () => {
    expect(defaultLanguage(catalog)).toBe("es");
  });

  it("en inglés deshabilita piper-es y deja piper-en", () => {
    const tts = optionsFor(catalog, "tts", "en");
    expect(tts.find((o) => o.id === "piper-es")).toMatchObject({ disabled: true, why: "no admite en" });
    expect(tts.find((o) => o.id === "piper-en")).toMatchObject({ disabled: false, why: null });
  });

  it("las opciones no disponibles quedan deshabilitadas con su motivo", () => {
    const llm = optionsFor(catalog, "llm", "es").find((o) => o.id === "qwen3-4b")!;
    expect(llm.disabled).toBe(true);
    expect(llm.label).toContain("Ollama no responde");
  });

  it("al cambiar de idioma se toman sus valores por defecto", () => {
    expect(defaultSelection(catalog, "en")).toEqual({
      language: "en",
      stt: "whisper-small",
      llm: "qwen3-1.7b",
      tts: "piper-en",
    });
  });

  it("detecta una selección inválida", () => {
    expect(selectionProblem(catalog, { ...defaultSelection(catalog, "en"), tts: "piper-es" })).toEqual({
      category: "tts",
      why: "no admite en",
    });
    expect(selectionProblem(catalog, defaultSelection(catalog, "es"))).toBeNull();
  });
});

const turn = (n: number, total: number | null, complete = true): TurnMetrics => ({
  type: "turn-metrics", delegated: false,
  turn: n,
  complete,
  language: "es",
  models: { stt: "a", llm: "b", tts: "c" },
  turn_detection_ms: 100 * n,
  stt_ms: 200 * n,
  llm_ttft_ms: complete ? 300 : null,
  tts_ttfb_ms: complete ? 50 : null,
  total_ms: total,
});

describe("métricas", () => {
  it("mediana con cantidad impar y par", () => {
    expect(median([3, 1, 2])).toBe(2);
    expect(median([4, 1, 2, 3])).toBe(3); // (2 + 3) / 2 redondeado
    expect(median([])).toBeNull();
  });

  it("resumen solo con turnos completos", () => {
    const summary = summarize([turn(1, 600), turn(2, 900), turn(3, 1200), turn(4, null, false)]);
    expect(summary.count).toBe(3);
    expect(summary.total_ms).toBe(900);
    expect(summary.stt_ms).toBe(400);
    expect(summary.llm_ttft_ms).toBe(300);
  });

  it("clasifica cada turno según la meta de 800 ms", () => {
    expect(goalStatus(turn(1, 650))).toBe("ok");
    expect(goalStatus(turn(1, 1200))).toBe("over");
    expect(goalStatus(turn(1, null, false))).toBe("incomplete");
  });
});
