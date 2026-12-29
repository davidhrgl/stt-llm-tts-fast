// Escritura progresiva de la conversación. Sin DOM ni reloj propio: la hora se le pasa.

const slice = (text: string, count: number) => (count >= text.length ? text : text.slice(0, Math.floor(count)));

export const join = (...parts: string[]) => parts.map((p) => p.trim()).filter(Boolean).join(" ");

/** Ritmo mínimo al escribir lo que dijo el usuario. */
const MIN_CPS = 40;
/** Lo que tarda como mucho en escribirse un texto provisional: el siguiente llega a los 700 ms. */
export const PARTIAL_MS = 600;
export const FINAL_MS = 800;

/** Mensaje del usuario: un texto que se corrige y crece con cada transcripción. */
export class TextWriter {
  private text = "";
  private count = 0;
  private rate = 0; // caracteres por ms
  private last = 0;

  /** Sustituye el texto. Lo ya mostrado se corrige en su sitio y el resto se escribe en `ms`. */
  set(text: string, now: number, ms: number) {
    this.read(now);
    this.text = text;
    this.count = Math.min(this.count, text.length);
    this.rate = Math.max(MIN_CPS / 1000, (text.length - this.count) / ms);
  }

  read(now: number): string {
    this.count = Math.min(this.text.length, this.count + Math.max(0, now - this.last) * this.rate);
    this.last = now;
    return slice(this.text, this.count);
  }

  get pending(): boolean {
    return this.count < this.text.length;
  }
}

const START_CPS = 15; // ritmo de habla normal
const CPS_RANGE = [8, 30] as const;
/** Si no llega el aviso de que una frase terminó de sonar, se sigue tras esta espera. */
const LOST_MS = 3000;

interface Segment {
  id: number;
  text: string;
  count: number;
  done: boolean;
  /** El TTS dice palabra a palabra por dónde va: no hay que estimarlo. */
  exact: boolean;
}

/**
 * Mensaje del agente: una cola de frases que se escriben al ritmo de la voz. Una frase
 * no empieza hasta que la anterior termina de sonar.
 */
export class SpeechWriter {
  private segments: Segment[] = [];
  private index = 0;
  private startedAt = 0;
  private last = 0;

  constructor(private cps = START_CPS) {}

  /** El ritmo medido, para empezar con él el mensaje siguiente. */
  get rate(): number {
    return this.cps;
  }

  has(id: number): boolean {
    return this.segments.some((s) => s.id === id);
  }

  add(id: number, text: string, now: number, spoken = true) {
    if (this.has(id)) return;
    this.advance(now);
    if (this.index === this.segments.length) this.startedAt = now;
    this.segments.push({ id, text: text.trim(), count: 0, done: !spoken, exact: false });
    this.advance(now);
  }

  progress(id: number, accumulated: string, now: number) {
    this.advance(now);
    const segment = this.segments.find((s) => s.id === id);
    if (!segment) return;
    segment.exact = true;
    segment.count = Math.min(segment.text.length, accumulated.trim().length);
  }

  /** La frase terminó de sonar: se completa y su duración ajusta el ritmo. */
  complete(id: number, now: number) {
    this.advance(now);
    const position = this.segments.findIndex((s) => s.id === id);
    if (position < 0) return;
    const segment = this.segments[position];
    const secs = (now - this.startedAt) / 1000;
    if (position === this.index && !segment.done && secs > 0.5 && segment.text.length >= 15) {
      const measured = Math.min(CPS_RANGE[1], Math.max(CPS_RANGE[0], segment.text.length / secs));
      this.cps = (this.cps + measured) / 2;
    }
    for (const s of this.segments.slice(0, position + 1)) s.done = true;
    this.advance(now);
  }

  /** La voz calló: los avisos del agente no traen su propio final. */
  silence(now: number) {
    this.advance(now);
    const current = this.segments[this.index];
    if (current) this.complete(current.id, now);
  }

  /** Lo que no se llegó a decir no se muestra. Devuelve las frases que quedan a medias. */
  interrupt(now: number): number[] {
    this.advance(now);
    const cut = this.segments.filter((s) => !s.done).map((s) => s.id);
    this.segments = this.segments
      .slice(0, this.index + 1)
      .map((s) => ({ ...s, text: slice(s.text, s.count).trimEnd(), done: true }));
    this.advance(now);
    return cut;
  }

  private advance(now: number) {
    const elapsed = Math.max(0, now - this.last);
    this.last = now;
    const current = this.segments[this.index];
    if (current && !current.done && !current.exact) {
      current.count = Math.min(current.text.length, current.count + (elapsed * this.cps) / 1000);
      const expected = (current.text.length / this.cps) * 1000;
      if (now - this.startedAt > expected + Math.max(LOST_MS, expected)) current.done = true;
    }
    while (this.segments[this.index]?.done) {
      this.segments[this.index].count = this.segments[this.index].text.length;
      this.index++;
      this.startedAt = now;
    }
  }

  /** Con `whole`, la frase en curso se muestra entera (movimiento reducido). */
  read(now: number, whole = false): string {
    this.advance(now);
    return join(
      ...this.segments
        .slice(0, this.index + 1)
        .map((s) => (whole && !s.exact ? s.text : slice(s.text, s.count))),
    );
  }

  get pending(): boolean {
    return this.index < this.segments.length;
  }
}
