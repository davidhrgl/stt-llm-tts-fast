import { afterEach, describe, expect, it, vi } from "vitest";
import {
  type Draft,
  MAX_BYTES,
  createVoice,
  deleteVoice,
  downloadName,
  draftProblem,
  formatClock,
  listVoices,
  isDead,
  isReadingText,
  READING_TEXTS,
  micErrorMessage,
  speechProblem,
  catalogVoices,
  generateSpeech,
  languagesLabel,
  modelInfo,
  modelName,
  voiceDetail,
} from "./voices";

const draft = (changes: Partial<Draft> = {}): Draft => ({
  name: "Mi voz", transcript: "", consent: true, audio: new Blob(["x"]), model: "", ...changes,
});

afterEach(() => vi.unstubAllGlobals());

describe("formulario", () => {
  it("solo se puede crear con audio, nombre y confirmación", () => {
    expect(draftProblem(draft())).toBeNull(); // la transcripción es opcional
    expect(draftProblem(draft({ audio: null }))).toContain("Graba o sube");
    expect(draftProblem(draft({ name: "  " }))).toContain("nombre");
    expect(draftProblem(draft({ consent: false }))).toContain("permiso");
    expect(draftProblem(draft({ audio: { size: MAX_BYTES + 1 } as Blob }))).toContain("20 MB");
  });

  it("el cronómetro no pasa del límite", () => {
    expect(formatClock(0)).toBe("0:00 / 0:30");
    expect(formatClock(9.9)).toBe("0:09 / 0:30");
    expect(formatClock(30.4)).toBe("0:30 / 0:30");
  });

  it("describe una voz", () => {
    const voice = { id: "a", name: "A", transcript: "Hola.", duration_seconds: 12, created_at: "", model: "m" };
    expect(voiceDetail(voice)).toBe("12,0 s · «Hola.»");
  });

  it("explica por qué no se puede grabar", () => {
    expect(micErrorMessage(new DOMException("", "NotAllowedError"))).toContain("permiso");
    expect(micErrorMessage(new DOMException("", "NotFoundError"))).toContain("ningún micrófono");
    expect(micErrorMessage("otro")).toContain("subir un archivo");
  });
});

describe("generar audio", () => {
  const ready = { voice: "a", text: "Hola", inSession: false, unavailable: null };

  it("dice qué falta", () => {
    expect(speechProblem(ready)).toBeNull();
    expect(speechProblem({ ...ready, voice: "" })).toContain("Elige una voz");
    expect(speechProblem({ ...ready, text: "  " })).toContain("Escribe");
    expect(speechProblem({ ...ready, inSession: true })).toContain("Termina la conversación");
    expect(speechProblem({ ...ready, unavailable: "falta el modelo" })).toContain("falta el modelo");
  });

  it("nombra la descarga", () => {
    expect(downloadName("Mi voz", "¡Hola, mañana!")).toBe("mi-voz-hola-manana.wav");
    expect(downloadName("声", "…")).toBe("audio.wav");
    expect(downloadName("a", "b ".repeat(80)).length).toBeLessThanOrEqual(54);
  });
});

it("distingue un micrófono mudo de una sala callada", () => {
  expect(isDead(new Float32Array(64))).toBe(true);
  expect(isDead(new Float32Array(64).fill(0.0005, 10, 12))).toBe(false);
});

describe("API", () => {
  it("envía el formulario completo", async () => {
    const fetch = vi.fn(async () => Response.json({ id: "a" }, { status: 201 }));
    vi.stubGlobal("fetch", fetch);
    expect(await createVoice(draft({ transcript: "Hola." }))).toEqual({ id: "a" });
    const [path, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    const form = init.body as FormData;
    expect([path, init.method]).toEqual(["/voices", "POST"]);
    expect([form.get("name"), form.get("transcript"), form.get("consent")]).toEqual(["Mi voz", "Hola.", "true"]);
    expect(form.get("audio")).toBeInstanceOf(Blob);
  });

  it("muestra el motivo del backend", async () => {
    vi.stubGlobal("fetch", async () => Response.json({ detail: { message: "Casi no se oye" } }, { status: 422 }));
    await expect(createVoice(draft())).rejects.toThrow("Casi no se oye");
    vi.stubGlobal("fetch", async () => new Response("<html>", { status: 502 }));
    await expect(deleteVoice("a")).rejects.toThrow("HTTP 502");
    vi.stubGlobal("fetch", async () => { throw new TypeError("Failed to fetch"); });
    await expect(listVoices()).rejects.toThrow("no responde");
  });
});

describe("modelo de clonación", () => {
  const model = {
    id: "m", name: "Modelo M", license: "MIT", languages: ["es"], default: true, available: true, reason: null,
  };

  it("dice la licencia y si es el único", () => {
    expect(modelInfo([model], "m").text).toBe("Licencia: MIT · Es el único disponible por ahora");
    expect(modelInfo([model, { ...model, id: "n" }], "m").text).toBe("Licencia: MIT");
    expect(modelInfo([], "").text).toBe("");
  });

  it("dice el motivo si no se puede usar", () => {
    const info = modelInfo([{ ...model, available: false, reason: "Falta descargar" }], "m");
    expect(info).toEqual({ text: "No se puede usar: Falta descargar", problem: true });
  });

  it("avisa de un modelo retirado", () => {
    expect(modelName([model], "m")).toBe("Modelo M");
    expect(modelName([model], "viejo")).toContain("ya no está");
  });
});

describe("voces del catálogo", () => {
  it("separa las de serie de las clonadas", () => {
    const tts = ["piper-es", "voice-abc"].map((id) => ({
      id, name: id, license: "", languages: ["es"], default_for: [], available: true, reason: null,
    }));
    expect(catalogVoices(tts).map((o) => o.id)).toEqual(["piper-es"]);
  });

  it("nombra sus idiomas", () => {
    expect(languagesLabel(["es"])).toBe("Español");
    expect(languagesLabel(["es", "en"])).toBe("Español e inglés");
  });

  it("cada tipo de voz va a su dirección", async () => {
    const calls: [string, unknown][] = [];
    vi.stubGlobal("fetch", async (path: string, init: RequestInit) => {
      calls.push([path, JSON.parse(String(init.body))]);
      return new Response("wav");
    });
    await generateSpeech("voice-abc", "Hola", "es");
    await generateSpeech("kokoro", "Hola", "es");
    expect(calls).toEqual([
      ["/voices/abc/speech", { text: "Hola", language: "es" }],
      ["/speech", { tts: "kokoro", text: "Hola", language: "es" }],
    ]);
  });
});

describe("textos para leer", () => {
  it("caben en los 30 segundos y llevan los números en letras", () => {
    for (const { text } of READING_TEXTS) {
      expect(text.length).toBeGreaterThan(200);
      expect(text.length).toBeLessThanOrEqual(310);
      expect(text).not.toMatch(/\d/);
    }
  });

  it("se distinguen de lo que escribe el usuario", () => {
    expect(isReadingText(READING_TEXTS[1].text)).toBe(true);
    expect(isReadingText(`${READING_TEXTS[1].text} Y algo más.`)).toBe(false);
  });
});
