// Módulos de la barra lateral. La dirección (`#voz`, `#clonacion`) dice cuál está abierto.

export type Module = "voz" | "clonacion";

export const MODULES: Record<Module, { title: string; subtitle: string }> = {
  voz: { title: "Banco de voz", subtitle: "STT → LLM → TTS" },
  clonacion: { title: "Clonación", subtitle: "Tu voz → audio" },
};

/** Misma regla que el script de index.html, que la aplica antes de pintar. */
export const moduleFrom = (hash: string): Module => (hash === "#clonacion" ? "clonacion" : "voz");
