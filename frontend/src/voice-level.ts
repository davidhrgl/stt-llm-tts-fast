// Convierte el audio de quien habla (agente o usuario) en lo que mueve la banda: tono (graves → agudos) y volumen.

export interface Voice {
  /** 0 = predominan los graves, 0,5 = medios, 1 = agudos. */
  pitch: number;
  /** Volumen de 0 a 1. */
  level: number;
}

/** Lo que se dibuja en un fotograma. */
export interface Reading extends Voice {
  /** Cuánto verde lleva la banda, de 0 a 1: el usuario está hablando. */
  green: number;
}

/** La banda en reposo: cinta lisa que apenas se mueve. */
export const CALM: Voice = { pitch: 0, level: 0.15 };

/** Zonas en Hz y su ganancia: los agudos de una voz llevan mucha menos energía que los graves. */
export const ZONES = [
  { from: 20, to: 250, gain: 2.5 },
  { from: 250, to: 2000, gain: 0.6 },
  { from: 2000, to: 12000, gain: 4 },
];
export const SILENCE_RMS = 0.006;
// El micrófono capta también la habitación: hasta que el backend confirma que es voz se
// pide más volumen, para que la banda no se mueva con el ruido.
export const ROOM_RMS = 0.03;
const LOUD_RMS = 0.16;
const ATTACK_MS = 60;
const RELEASE_MS = 250;
// El color va más despacio que la forma: no parpadea entre palabras.
const GREEN_IN_MS = 150;
const GREEN_OUT_MS = 500;

const clamp = (x: number) => Math.max(0, Math.min(1, x));

/** Mide un instante. `spectrum` en dB y `wave` en [-1, 1], como los da un AnalyserNode. */
export function measure(spectrum: Float32Array, wave: Float32Array, sampleRate: number, silence = SILENCE_RMS): Voice {
  let sum = 0;
  for (const x of wave) sum += x * x;
  const rms = Math.sqrt(sum / wave.length);
  if (rms < silence) return CALM;

  const hz = sampleRate / 2 / spectrum.length;
  const zones = ZONES.map(({ from, to, gain }) => {
    let power = 0;
    const last = Math.min(spectrum.length - 1, Math.floor(to / hz));
    for (let i = Math.ceil(from / hz); i <= last; i++) power += 10 ** (spectrum[i] / 10);
    return Math.sqrt(power) * gain;
  });
  const total = zones[0] + zones[1] + zones[2];
  return {
    pitch: total > 0 ? clamp((zones[1] * 0.5 + zones[2]) / total) : 0,
    level: Math.max(CALM.level, clamp(Math.sqrt(rms / LOUD_RMS))),
  };
}

/** Sube rápido y baja despacio, para que la banda no tiemble y vuelva a la calma con suavidad. */
export function follow(from: Voice, to: Voice, ms: number): Voice {
  const step = (a: number, b: number) => a + (b - a) * (1 - Math.exp(-ms / (b > a ? ATTACK_MS : RELEASE_MS)));
  return { pitch: step(from.pitch, to.pitch), level: step(from.level, to.level) };
}

export type Speaker = "agent" | "user";

/** A quién sigue la banda: al agente mientras suena; si calla, al usuario. */
export function pick(agent: Voice, user: Voice, agentSpeaking: boolean): Voice {
  return agentSpeaking || agent !== CALM ? agent : user;
}

/** Verde solo si el backend confirma que hablas, llega sonido y el agente no está hablando. */
export const isUserHeard = (agent: Voice, user: Voice, agentSpeaking: boolean, userSpeaking: boolean): boolean =>
  !agentSpeaking && agent === CALM && userSpeaking && user !== CALM;

export function followGreen(from: number, heard: boolean, ms: number): number {
  const to = heard ? 1 : 0;
  return from + (to - from) * (1 - Math.exp(-ms / (heard ? GREEN_IN_MS : GREEN_OUT_MS)));
}

/** Un analizador por pista. No la reproduce: de eso se encarga el <audio> de la página. */
class Source {
  private readonly node: MediaStreamAudioSourceNode;
  private readonly analyser: AnalyserNode;
  private readonly spectrum: Float32Array<ArrayBuffer>;
  private readonly wave: Float32Array<ArrayBuffer>;

  constructor(private readonly context: AudioContext, track: MediaStreamTrack) {
    this.analyser = context.createAnalyser();
    this.analyser.fftSize = 2048;
    this.analyser.smoothingTimeConstant = 0; // ya suaviza follow()
    this.spectrum = new Float32Array(this.analyser.frequencyBinCount);
    this.wave = new Float32Array(this.analyser.fftSize);
    this.node = context.createMediaStreamSource(new MediaStream([track]));
    this.node.connect(this.analyser);
  }

  read(silence: number): Voice {
    this.analyser.getFloatFrequencyData(this.spectrum);
    this.analyser.getFloatTimeDomainData(this.wave);
    return measure(this.spectrum, this.wave, this.context.sampleRate, silence);
  }

  close() {
    this.node.disconnect();
  }
}

/** Escucha las dos voces y da una sola lectura, con un solo suavizado entre ambas. */
export class VoiceMeter {
  agentSpeaking = false;
  userSpeaking = false;
  private context: AudioContext | null = null;
  private sources: Partial<Record<Speaker, Source>> = {};
  private voice = CALM;
  private green = 0;
  private last = 0;

  /** Llamar desde un gesto del usuario: si no, el navegador deja el contexto suspendido. */
  start() {
    this.stop();
    this.context = new AudioContext();
  }

  listen(speaker: Speaker, track: MediaStreamTrack) {
    if (!this.context) return;
    this.sources[speaker]?.close();
    this.sources[speaker] = new Source(this.context, track);
  }

  stop() {
    this.sources.agent?.close();
    this.sources.user?.close();
    this.sources = {};
    this.agentSpeaking = this.userSpeaking = false;
    void this.context?.close();
    this.context = null;
  }

  /** Valor para este fotograma. Sin voz, vuelve poco a poco a la calma. */
  read(now: number): Reading {
    const agent = this.sources.agent?.read(SILENCE_RMS) ?? CALM;
    const user = this.sources.user?.read(this.userSpeaking ? SILENCE_RMS : ROOM_RMS) ?? CALM;
    const ms = Math.min(100, now - this.last);
    this.voice = follow(this.voice, pick(agent, user, this.agentSpeaking), ms);
    this.green = followGreen(this.green, isUserHeard(agent, user, this.agentSpeaking, this.userSpeaking), ms);
    this.last = now;
    return { ...this.voice, green: this.green };
  }
}
