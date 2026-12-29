import { describe, expect, it, vi, afterEach } from "vitest";
import { estimateSeconds, expectedLabel, learn, loadFactors, progress, remainingLabel } from "./speech-progress";

afterEach(() => vi.unstubAllGlobals());

describe("estimación", () => {
  it("se acerca a lo medido", () => {
    const measured: [string, number, number, number?][] = [
      ["piper-es", 500, 1.0], ["kokoro", 500, 7.6], ["supertonic", 60, 1.3],
      ["voice-a", 60, 4.0, 17.8], ["voice-a", 300, 12.3, 17.8], ["voice-b", 300, 15.4, 35.7],
    ];
    for (const [id, chars, real, reference] of measured) {
      const ratio = estimateSeconds(id, chars, {}, reference) / real;
      expect(ratio, `${id} ${chars}`).toBeGreaterThan(0.75);
      expect(ratio, `${id} ${chars}`).toBeLessThan(1.25);
    }
  });

  it("aprende por voz y no salta con un caso raro", () => {
    let factors = learn({}, "kokoro", 5, 15); // el triple de lo previsto: a medias, el doble
    expect(estimateSeconds("kokoro", 300, factors)).toBeCloseTo(2 * estimateSeconds("kokoro", 300, {}));
    expect(estimateSeconds("supertonic", 300, factors)).toBe(estimateSeconds("supertonic", 300, {}));
    factors = learn(factors, "kokoro", 10, 40);
    expect(factors.kokoro).toBe(5); // entre 2 y 8
    expect(learn({}, "kokoro", 1, 1000).kokoro).toBe(10);
  });

  it("ignora lo guardado si está dañado", () => {
    vi.stubGlobal("localStorage", { getItem: () => '{"a":2,"b":"x","c":-1}' });
    expect(loadFactors()).toEqual({ a: 2 });
    vi.stubGlobal("localStorage", { getItem: () => "{" });
    expect(loadFactors()).toEqual({});
  });
});

describe("progreso", () => {
  it("siempre avanza y nunca llega al final", () => {
    const points = [0, 2, 5, 8, 8.5, 9, 10, 12, 20, 100].map((t) => progress(t, 10));
    expect(points[0]).toBe(0);
    expect(points[2]).toBe(0.5);
    for (let i = 1; i < points.length; i++) expect(points[i]).toBeGreaterThan(points[i - 1]);
    expect(points.at(-1)).toBeLessThan(0.95);
  });

  it("dice cuánto tardará y cuánto falta", () => {
    expect(expectedLabel(0.4)).toBe("Tardará un momento");
    expect(expectedLabel(12.4)).toBe("Tardará unos 12 s");
    expect(expectedLabel(75)).toBe("Tardará unos 1 min 15 s");
    expect(remainingLabel(2, 12)).toBe("Faltan unos 10 s");
    expect(remainingLabel(11.5, 12)).toBe("Casi listo…");
    expect(remainingLabel(20, 12)).toBe("Tarda más de lo previsto: lleva 20 s");
  });
});
