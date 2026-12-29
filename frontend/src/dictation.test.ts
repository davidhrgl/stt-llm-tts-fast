import { describe, expect, it } from "vitest";
import { FINAL_MS, PARTIAL_MS, SpeechWriter, TextWriter, join } from "./dictation";

describe("mensaje del usuario", () => {
  it("se escribe poco a poco y termina a tiempo", () => {
    const w = new TextWriter();
    w.set("Hola, buenas tardes, quisiera saber algo.", 0, PARTIAL_MS);
    const half = w.read(PARTIAL_MS / 2);
    expect(half.length).toBeGreaterThan(5);
    expect(half.length).toBeLessThan(30);
    expect(w.pending).toBe(true);
    expect(w.read(PARTIAL_MS)).toBe("Hola, buenas tardes, quisiera saber algo.");
    expect(w.pending).toBe(false);
  });

  it("corrige en su sitio, sin volver a empezar", () => {
    const w = new TextWriter();
    w.set("Hola buenos", 0, 100);
    w.read(1000);
    w.set("Hola, buenas tardes", 1000, PARTIAL_MS);
    expect(w.read(1000)).toBe("Hola, buena");
    w.set("Sí", 1100, FINAL_MS);
    expect(w.read(1100)).toBe("Sí");
  });

  it("un texto largo también termina antes de un segundo", () => {
    const w = new TextWriter();
    w.set("a".repeat(900), 5000, FINAL_MS);
    expect(w.read(5999)).toHaveLength(900);
  });
});

const FIRST = "Oaxaca es una ciudad preciosa."; // 30 caracteres: 2 s a 15 por segundo

describe("mensaje del agente", () => {
  it("avanza al ritmo de la voz", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    expect(w.read(1000)).toHaveLength(15);
    expect(w.read(2000)).toBe(FIRST);
    expect(w.pending).toBe(true); // aún no ha terminado de sonar
  });

  it("la segunda frase espera a que la primera termine de sonar", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.add(2, "Visita Monte Albán.", 100);
    expect(w.read(2500)).toBe(FIRST);
    w.complete(1, 3000);
    expect(w.read(3000)).toBe(FIRST);
    expect(w.read(3400)).toMatch(/^Oaxaca es una ciudad preciosa\. Vis?i?t?a?/);
    w.complete(2, 5000);
    expect(w.read(5000)).toBe(`${FIRST} Visita Monte Albán.`);
    expect(w.pending).toBe(false);
  });

  it("aprende la velocidad de la voz", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.complete(1, 3000); // 10 por segundo
    expect(w.rate).toBe(12.5);
  });

  it("al interrumpir no aparece el resto", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.add(2, "Otra frase.", 0);
    expect(w.interrupt(1000)).toEqual([1, 2]);
    expect(w.read(9000)).toBe("Oaxaca es una c");
    expect(w.pending).toBe(false);
    w.complete(2, 9000);
    expect(w.read(9000)).toBe("Oaxaca es una c");
  });

  it("con la pestaña en segundo plano se pone al día de una vez", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.read(16);
    expect(w.read(60_000)).toBe(FIRST);
    expect(w.pending).toBe(false); // aviso perdido: no se queda bloqueado
  });

  it("al callar la voz se completa la frase en curso, no las que faltan", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.add(2, "Otra frase.", 0);
    w.silence(1000);
    expect(w.read(1000)).toBe(FIRST);
    expect(w.pending).toBe(true);
  });

  it("usa el progreso por palabras si el TTS lo da", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.progress(1, "Oaxaca es", 1500);
    expect(w.read(1900)).toBe("Oaxaca es");
  });

  it("con movimiento reducido muestra la frase entera", () => {
    const w = new SpeechWriter();
    w.add(1, FIRST, 0);
    w.add(2, "Otra frase.", 0);
    expect(w.read(10, true)).toBe(FIRST);
  });

  it("lo que no se dice en voz alta aparece al momento", () => {
    const w = new SpeechWriter();
    w.add(1, "código", 0, false);
    expect(w.read(0)).toBe("código");
    expect(w.pending).toBe(false);
  });
});

it("une fragmentos sin espacios de más", () => {
  expect(join(" Hola ", "", "mundo")).toBe("Hola mundo");
});
