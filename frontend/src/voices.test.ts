import { afterEach, describe, expect, it, vi } from "vitest";
import {
  type Clip,
  type Draft,
  MAX_BYTES,
  clipsSummary,
  nameClip,
  createVoice,
  deleteVoice,
  downloadName,
  draftProblem,
  formatClock,
  listVoices,
  isDead,
  READING_TEXTS,
  micErrorMessage,
  speechProblem,
  catalogVoices,
  generateSpeech,
  modelInfo,
  modelName,
  voiceDetail,
} from "./voices";

const clip = (changes: Partial<Clip> = {}): Clip => ({
  title: "Grabación 1", audio: new Blob(["x"]), transcript: "", seconds: 20, ...changes,
});
const draft = (changes: Partial<Draft> = {}): Draft => ({
  name: "Mi voz", consent: true, clips: [clip()], model: "", ...changes,
});

afterEach(() => vi.unstubAllGlobals());

describe("formulario", () => {
  it("solo se puede crear con audio, nombre y confirmación", () => {
    expect(draftProblem(draft())).toBeNull(); // la transcripción es opcional
    expect(draftProblem(draft({ clips: [] }))).toContain("Graba o sube");
    expect(draftProblem(draft({ clips: [] }), 2)).toContain("Elige al menos un audio");
    expect(draftProblem(draft({ name: "  " }))).toContain("nombre");
    expect(draftProblem(draft({ consent: false }))).toContain("permiso");
  });

  it("dice qué audio no sirve y si entre todos se pasan", () => {
    const problem = (...clips: Clip[]) => draftProblem(draft({ clips }));
    expect(problem(clip({ audio: { size: MAX_BYTES + 1 } as Blob }))).toContain("20 MB");
    expect(problem(clip(), clip({ title: "Grabación 2", seconds: 3 }))).toBe("Grabación 2: es demasiado corto: mínimo 5 segundos");
    expect(problem(clip({ seconds: 31 }))).toContain("máximo 30");
    expect(problem(clip({ seconds: 30.2 }), clip())).toBeNull(); // se detuvo sola a los 30
    expect(problem(clip(), clip(), clip())).toContain("superan los 50");
    expect(problem(clip({ seconds: null }))).toBeNull(); // lo mide el backend
  });

  it("resume lo elegido y nombra el audio que rechaza el backend", () => {
    expect(clipsSummary([clip(), clip({ seconds: 25.6 })], 3)).toBe("2 de 3 elegidos · 46 s de 50 s");
    const clips = [clip(), clip({ title: "Grabación 4" })];
    expect(nameClip("Audio 2: Casi no se oye la voz", clips)).toBe("Grabación 4: Casi no se oye la voz");
    expect(nameClip("Ponle un nombre", clips)).toBe("Ponle un nombre");
  });

  it("el cronómetro no pasa del límite", () => {
    expect(formatClock(0)).toBe("0:00 / 0:30");
    expect(formatClock(9.9)).toBe("0:09 / 0:30");
    expect(formatClock(30.4)).toBe("0:30 / 0:30");
  });

  it("describe una voz", () => {
    const voice = { id: "a", name: "A", transcript: "Hola.", duration_seconds: 12, created_at: "", model: "m", clips: 1 };
    expect(voiceDetail(voice)).toBe("12,0 s · «Hola.»");
    expect(voiceDetail({ ...voice, clips: 2 })).toBe("12,0 s · 2 audios · «Hola.»");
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
    expect(await createVoice(draft({ clips: [clip({ transcript: "Hola." }), clip()] }))).toEqual({ id: "a" });
    const [path, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    const form = init.body as FormData;
    expect([path, init.method]).toEqual(["/voices", "POST"]);
    expect([form.get("name"), form.get("consent")]).toEqual(["Mi voz", "true"]);
    expect(form.getAll("transcript")).toEqual(["Hola.", ""]); // uno por audio, aunque esté vacío
    expect(form.getAll("audio")).toHaveLength(2);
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
});
