// Convierte el audio del agente en lo que mueve la banda: tono (graves → agudos) y volumen.

export interface Voice {
  /** 0 = predominan los graves, 0,5 = medios, 1 = agudos. */
  pitch: number;
  /** Volumen de 0 a 1. */
  level: number;
}

/** La banda en reposo: cinta lisa que apenas se mueve. */
export const CALM: Voice = { pitch: 0, level: 0.15 };

/** Zonas en Hz y su ganancia: los agudos de una voz llevan mucha menos energía que los graves. */
export const ZONES = [
  { from: 20, to: 250, gain: 2.5 },
  { from: 250, to: 2000, gain: 0.6 },
  { from: 2000, to: 12000, gain: 4 },
];
const SILENCE_RMS = 0.006;
const LOUD_RMS = 0.16;
const ATTACK_MS = 60;
const RELEASE_MS = 250;

const clamp = (x: number) => Math.max(0, Math.min(1, x));

/** Mide un instante. `spectrum` en dB y `wave` en [-1, 1], como los da un AnalyserNode. */
export function measure(spectrum: Float32Array, wave: Float32Array, sampleRate: number): Voice {
  let sum = 0;
  for (const x of wave) sum += x * x;
  const rms = Math.sqrt(sum / wave.length);
  if (rms < SILENCE_RMS) return CALM;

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

/** Escucha una pista sin reproducirla (de eso se encarga el <audio> de la página). */
export class VoiceMeter {
  private context: AudioContext | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private analyser: AnalyserNode | null = null;
  private spectrum = new Float32Array(0);
  private wave = new Float32Array(0);
  private voice = CALM;
  private last = 0;

  /** Llamar desde un gesto del usuario: si no, el navegador deja el contexto suspendido. */
  start() {
    this.stop();
    this.context = new AudioContext();
  }

  listen(track: MediaStreamTrack) {
    if (!this.context) return;
    this.source?.disconnect();
    this.analyser = this.context.createAnalyser();
    this.analyser.fftSize = 2048;
    this.analyser.smoothingTimeConstant = 0; // ya suaviza follow()
    this.spectrum = new Float32Array(this.analyser.frequencyBinCount);
    this.wave = new Float32Array(this.analyser.fftSize);
    this.source = this.context.createMediaStreamSource(new MediaStream([track]));
    this.source.connect(this.analyser);
  }

  stop() {
    this.source?.disconnect();
    this.source = null;
    this.analyser = null;
    void this.context?.close();
    this.context = null;
  }

  /** Valor para este fotograma. Sin audio, vuelve poco a poco a la calma. */
  read(now: number): Voice {
    let target = CALM;
    if (this.analyser && this.context) {
      this.analyser.getFloatFrequencyData(this.spectrum);
      this.analyser.getFloatTimeDomainData(this.wave);
      target = measure(this.spectrum, this.wave, this.context.sampleRate);
    }
    this.voice = follow(this.voice, target, Math.min(100, now - this.last));
    this.last = now;
    return this.voice;
  }
}
