import { describe, expect, it } from "vitest";
import { CALM, ROOM_RMS, type Voice, follow, measure, pick, followGreen, isUserHeard } from "./voice-level";

const RATE = 48_000;
const BINS = 1024;

/** Espectro en dB con toda la energía cerca de una frecuencia. */
function tone(hz: number): Float32Array {
  const spectrum = new Float32Array(BINS).fill(-120);
  spectrum[Math.round(hz / (RATE / 2 / BINS))] = -20;
  return spectrum;
}
const wave = (amplitude: number) => Float32Array.from({ length: 2048 }, (_, i) => amplitude * Math.sin(i / 5));

describe("medida de la voz", () => {
  it("en silencio está en calma", () => {
    expect(measure(tone(1000), wave(0.001), RATE)).toEqual(CALM);
    expect(measure(new Float32Array(BINS).fill(-Infinity), wave(0), RATE)).toEqual(CALM);
  });

  it("distingue graves, medios y agudos", () => {
    expect(measure(tone(120), wave(0.2), RATE).pitch).toBeLessThan(0.1);
    expect(measure(tone(900), wave(0.2), RATE).pitch).toBeCloseTo(0.5, 1);
    expect(measure(tone(6000), wave(0.2), RATE).pitch).toBeGreaterThan(0.9);
  });

  it("a más volumen, más nivel, sin pasar de 1", () => {
    const [soft, normal, loud] = [0.02, 0.1, 1].map((a) => measure(tone(900), wave(a), RATE).level);
    expect(soft).toBeLessThan(normal);
    expect(normal).toBeLessThan(loud);
    expect(loud).toBe(1);
  });
});

describe("suavizado", () => {
  const loud: Voice = { pitch: 1, level: 1 };

  it("sube más rápido de lo que baja", () => {
    const up = follow(CALM, loud, 50).pitch;
    const down = 1 - follow(loud, CALM, 50).pitch;
    expect(up).toBeGreaterThan(down);
  });

  it("vuelve a la calma en alrededor de un segundo", () => {
    let v = loud;
    for (let i = 0; i < 60; i++) v = follow(v, CALM, 1000 / 60);
    expect(v.pitch).toBeLessThan(0.05);
    expect(v.level).toBeCloseTo(CALM.level, 1);
  });
});

describe("de quién es la voz", () => {
  const agent: Voice = { pitch: 0.4, level: 0.8 };
  const user: Voice = { pitch: 0.6, level: 0.5 };

  it("sigue al usuario cuando el agente calla", () => {
    expect(pick(CALM, user, false)).toBe(user);
    expect(pick(CALM, CALM, false)).toBe(CALM);
  });

  it("si suenan los dos, sigue al agente, también en sus pausas", () => {
    expect(pick(agent, user, true)).toBe(agent);
    expect(pick(CALM, user, true)).toBe(CALM);
    expect(pick(agent, user, false)).toBe(agent); // todavía suena lo último que envió
  });

  it("el ruido de la habitación no llega al umbral del micrófono", () => {
    expect(measure(tone(900), wave(0.02), RATE, ROOM_RMS)).toEqual(CALM);
    expect(measure(tone(900), wave(0.1), RATE, ROOM_RMS)).not.toEqual(CALM);
  });
});

describe("verde al hablar", () => {
  const loud = { pitch: 0.5, level: 0.8 };

  it("solo si hablas, suena y el agente calla", () => {
    expect(isUserHeard(CALM, loud, false, true)).toBe(true);
    expect(isUserHeard(CALM, CALM, false, true)).toBe(false); // micrófono abierto en silencio
    expect(isUserHeard(CALM, loud, false, false)).toBe(false); // ruido, no voz
    expect(isUserHeard(loud, loud, true, true)).toBe(false);
    expect(isUserHeard(loud, CALM, false, false)).toBe(false); // el final de lo que dice el agente
  });

  it("no parpadea entre palabras y acaba por irse", () => {
    let green = followGreen(1, false, 120);
    expect(green).toBeGreaterThan(0.75);
    for (let i = 0; i < 40; i++) green = followGreen(green, false, 100);
    expect(green).toBeLessThan(0.01);
  });
});
