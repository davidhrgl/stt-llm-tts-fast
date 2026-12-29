// Cuánto tardará en generarse un audio. El backend no informa del avance: se estima con tiempos
// medidos (openspec/changes/archive/2026-12-29-add-speech-progress/design.md) y se corrige con cada generación.

const KEY = "tiempos-de-audio";

/** Segundos fijos y por carácter de los TTS de serie. */
const STOCK: Record<string, [number, number]> = {
  "piper-es": [0.2, 0.0017],
  "piper-en": [0.2, 0.0017],
  kokoro: [0.5, 0.015],
  supertonic: [0.5, 0.015],
};
const CLONED_PER_CHAR = 0.036;
/** Preparar la referencia de una voz clonada, por cada segundo que dura. */
const PER_REFERENCE_SEC = 0.11;

/** Por voz, cuántas veces más (o menos) de lo previsto tarda en este equipo. */
export type Factors = Record<string, number>;

/** `referenceSecs`: duración del audio de una voz clonada; sin él, es un TTS de serie. */
export function estimateSeconds(id: string, chars: number, factors: Factors, referenceSecs?: number): number {
  const [fixed, perChar] =
    referenceSecs === undefined ? (STOCK[id] ?? STOCK.kokoro) : [referenceSecs * PER_REFERENCE_SEC, CLONED_PER_CHAR];
  return (fixed + perChar * chars) * (factors[id] ?? 1);
}

/** Corrige el factor de la voz: a medias con lo anterior, para que un caso raro no lo descuadre. */
export function learn(factors: Factors, id: string, expected: number, actual: number): Factors {
  const before = factors[id] ?? 1;
  const seen = before * (actual / expected);
  return { ...factors, [id]: Math.min(Math.max((before + seen) / 2, 0.2), 10) };
}

const LINEAR = 0.85;
const LAST = 0.1; // lo que aún puede avanzar si se retrasa: nunca pasa del 95 %

/** De 0 a 0,95: cerca de lo previsto avanza cada vez más despacio. */
export function progress(elapsed: number, expected: number): number {
  const done = elapsed / expected;
  const late = done - LINEAR;
  return late <= 0 ? done : LINEAR + (LAST * late) / (late + 0.5);
}

const seconds = (secs: number) => (secs < 60 ? `${Math.round(secs)} s` : `${Math.floor(secs / 60)} min ${Math.round(secs % 60)} s`);

export const expectedLabel = (expected: number): string =>
  expected < 1.5 ? "Tardará un momento" : `Tardará unos ${seconds(expected)}`;

export function remainingLabel(elapsed: number, expected: number): string {
  const left = expected - elapsed;
  if (left >= 1) return `Faltan unos ${seconds(Math.ceil(left))}`;
  if (elapsed < expected * 1.25 + 1) return "Casi listo…";
  return `Tarda más de lo previsto: lleva ${seconds(elapsed)}`;
}

export function loadFactors(): Factors {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}") as Factors;
    return Object.fromEntries(Object.entries(saved).filter(([, f]) => Number.isFinite(f) && f > 0));
  } catch {
    return {}; // sin almacenamiento, o ilegible: valen los tiempos medidos
  }
}

export function saveFactors(factors: Factors) {
  try {
    localStorage.setItem(KEY, JSON.stringify(factors));
  } catch {
    // sin almacenamiento, lo aprendido dura hasta recargar
  }
}
