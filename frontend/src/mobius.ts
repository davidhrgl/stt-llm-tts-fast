// Banda de Möbius (WebGL2) vista a través de un cristal acanalado.
// Portada de design/stitch/mobius.js (maqueta v4): mismos shaders y geometría.

import { CALM, type Reading } from "./voice-level";

const VS = `#version 300 es
  precision highp float; precision highp int;
  layout(location=0) in vec4 a;            // u, v (o altura), través, azar
  uniform float t, level, w; uniform int kind; uniform vec2 scale; uniform float cy;
  out vec3 P; out vec4 A;
  const float TAU = 6.2831853;
  float hash(float n) { return fract(sin(n * 127.1) * 43758.5453); }
  vec3 C(float u) { return vec3(2.1 * cos(u), .47 * sin(2. * u) + .04 * sin(2. * u + t), .7 * sin(u)); }
  void main() {
    float u = a.x; vec3 c = C(u), T = normalize(C(u + .01) - c), p;
    vec3 N = normalize(vec3(-T.z, 0., T.x));
    float phi = u * .5 - .8 + .16 * sin(t * .5);   // media vuelta: una sola cara
    if (kind == 2) phi += (hash(a.w + 5.) - .5) * 5.;
    vec3 W = cos(phi) * vec3(0, 1, 0) + sin(phi) * N;
    if (kind == 0) {
      float h = (.50 + .07 * sin(3. * u - t * 1.6) * level) * mix(.3, 1., w);
      p = c + W * a.y * h + normalize(cross(T, W)) * .07 * sin(a.y * 3. + u * 2. + t) * level;
    } else if (kind == 1) {
      float s = sign(a.y), h = abs(a.y);
      float H = (.74 + .16 * sin(u * 4. - t * 3.) * level) * mix(.3, 1., w);
      float leaf = .050 * pow(1. - h, .85) * (.6 + 1.7 * h);
      p = c + W * s * h * H + T * (a.z * leaf + .10 * h * h) + cross(T, W) * .05 * sin(h * 3.);
    } else {
      float r = hash(a.w), beat = .5 + .5 * sin(t * (6. + 8. * hash(a.w + 9.)) + r * TAU);
      float burst = pow(.5 + .5 * sin(u * 5. + t * 1.7), 2.);
      float H = (.17 + .36 * r * beat + .68 * pow(r, 5.) * (.35 + burst)) * mix(.25, 1., w) * (.6 + .4 * level);
      p = c + W * a.y * H + T * (a.z * .040 * (1. - a.y) + (hash(a.w + 3.) - .5) * .22 * a.y);
    }
    P = p; A = a;
    float ry = .2 * sin(t * .3), rx = .3;
    p.xz = mat2(cos(ry), -sin(ry), sin(ry), cos(ry)) * p.xz;
    p.yz = mat2(cos(rx), sin(rx), -sin(rx), cos(rx)) * p.yz;
    p.xy = mat2(.995, .1, -.1, .995) * p.xy;
    float k = 6. / (6. - p.z);
    P = p;
    gl_Position = vec4(p.xy * k * scale + vec2(0, cy), -p.z * .3, 1);
  }`;
const FS = `#version 300 es
  precision highp float; precision highp int;
  in vec3 P; in vec4 A; out vec4 o;
  uniform float t, w, claro, verde; uniform int kind;
  vec3 LIME, VIO, COB, ICE;                 // en modo claro, tonos algo más hondos para que se distingan sobre blanco
  vec3 ramp(float x) {
    x = fract(x) * 4.; float f = smoothstep(0., 1., fract(x));
    return x < 1. ? mix(LIME, VIO, f) : x < 2. ? mix(VIO, COB, f) : x < 3. ? mix(COB, VIO, f) : mix(VIO, LIME, f);
  }
  void main() {
    LIME = mix(vec3(.655, 1., .514), vec3(.55, .92, .47), claro); VIO = mix(vec3(.616, .482, 1.), vec3(.69, .59, 1.), claro);
    COB = mix(vec3(.18, .36, .86), vec3(.42, .55, .95), claro); ICE = vec3(.933, .949, 1.);
    VIO = mix(VIO, mix(vec3(.50, .96, .40), vec3(.47, .88, .40), claro), verde);          // habla el usuario: todo en verdes
    COB = mix(COB, mix(vec3(.24, .78, .32), vec3(.33, .77, .38), claro), verde);
    vec3 n = normalize(cross(dFdx(P), dFdy(P))); if (n.z < 0.) n = -n;
    float u = A.x / 6.2831853, f = 1. - n.z, spec = pow(max(dot(n, normalize(vec3(-.35, .75, .55))), 0.), 14.);
    vec3 c; float al;
    if (kind == 0) {
      float v = abs(A.y), edge = smoothstep(.965, .995, v), rim = smoothstep(.55, 1., v);
      float inner = smoothstep(.52, .40, v) * smoothstep(.05, .42, v);      // segunda lámina, como un pliegue
      c = ramp(u + t * .03 + A.y * .10);
      al = .13 + .30 * f * f + .22 * rim + .24 * inner + .25 * spec;
      c = mix(c, mix(ICE, c * .80, claro), .30 * spec + .45 * edge); al = max(al * (1. + .5 * claro), edge * .95) * w;
    } else if (kind == 1) {
      float h = abs(A.y);
      c = ramp(u + t * .03 + h * .12 * sign(A.y));
      float lit = .5 + .5 * A.z;
      c = mix(c * mix(.42, .90, claro), mix(c, ICE, .22), smoothstep(0., 1., lit)) + ICE * .35 * smoothstep(.16, 0., h);
      al = .88 * smoothstep(0., .35, w);
    } else {
      c = ramp(u + t * .03 + (fract(A.w * .37) - .5) * .16);
      c = mix(c * mix(.38, .89, claro), mix(c, ICE, .18), smoothstep(-.4, .4, A.z) * .75 + .25 * A.y);
      al = .92 * smoothstep(0., .35, w);
    }
    if (kind != 0) c = mix(c, ICE, .26 * claro);      // púas opacas: más suaves sobre blanco
    o = vec4(c * al, al * (kind == 0 ? mix(.55, 1., claro) : 1.));
  }`;
const VQ = `#version 300 es
  void main() { gl_Position = vec4(vec2(gl_VertexID & 1, gl_VertexID >> 1) * 4. - 1., 0, 1); }`;
const FQ = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D s; uniform vec2 res; uniform float dpr, claro; out vec4 o;
  void main() {
    vec2 px = gl_FragCoord.xy, uv = px / res;
    float rib = 15. * dpr, f = fract(px.x / rib) - .5;                       // f: posición dentro de cada canal
    vec2 q = uv + vec2(f * abs(f) * 15. * dpr / res.x, 0);                   // cada canal actúa de lente
    vec4 c = .72 * textureLod(s, q, 0.) + .28 * textureLod(s, q, 2.);
    vec4 st = vec4(0); float sum = 0.;                                       // estelas verticales en el vidrio
    for (int i = -7; i <= 7; i++) {
      float g = exp(-float(i * i) / 16.); sum += g;
      st += g * textureLod(s, vec2((floor(px.x / rib) + .5) * rib / res.x, uv.y + float(i) * .022), 4.);
    }
    st /= sum;
    vec4 halo = textureLod(s, uv, 6.);
    float mas = 1. - .45 * claro;
    c += (st * (.38 + .50 * smoothstep(-.1, .5, f)) + halo * .28) * mix(1., (1. - c.a) * mas, claro);
    float line = smoothstep(.40, .5, f), dark = smoothstep(-.30, -.5, f);
    float mask = smoothstep(0., .22, uv.y) * smoothstep(1., .8, uv.y);
    c.rgb *= 1. - mix(.22, .10, claro) * dark;
    c += mix(vec4(.75, .78, 1., 1.) * .075, vec4(.12, .23, .54, 1.) * .07 * (1. - c.a), claro) * line * mask;
    c = min(c, vec4(1)); c.a = clamp(max(c.a, max(c.r, max(c.g, c.b))), 0., 1.);
    o = c;
  }`;

const TAU = Math.PI * 2;
const clamp = (x: number) => Math.max(0, Math.min(1, x));

interface Program {
  use(): void;
  at(name: string): WebGLUniformLocation | null;
}

function program(gl: WebGL2RenderingContext, vertex: string, fragment: string): Program {
  const p = gl.createProgram();
  for (const [kind, source] of [[gl.VERTEX_SHADER, vertex], [gl.FRAGMENT_SHADER, fragment]] as const) {
    const s = gl.createShader(kind)!;
    gl.shaderSource(s, source);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) ?? "shader");
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) ?? "programa");
  const cache = new Map<string, WebGLUniformLocation | null>();
  return {
    use: () => gl.useProgram(p),
    at: (name) => {
      if (!cache.has(name)) cache.set(name, gl.getUniformLocation(p, name));
      return cache.get(name)!;
    },
  };
}

type Add = (...v: number[]) => void;

function mesh(gl: WebGL2RenderingContext, fill: (add: Add) => void) {
  const d: number[] = [];
  fill((...v) => d.push(...v));
  const vao = gl.createVertexArray();
  gl.bindVertexArray(vao);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0);
  return { vao, n: d.length / 4 };
}

const quad = (add: Add, a: number[], b: number[], c: number[], d: number[]) =>
  [a, b, c, b, d, c].forEach((v) => add(...v));

/** Cinta lisa (graves). */
function ribbon(add: Add) {
  const N = 260, M = 40;
  for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
    const u = (i / N) * TAU, u2 = ((i + 1) / N) * TAU, v = (j / M) * 2 - 1, v2 = ((j + 1) / M) * 2 - 1;
    quad(add, [u, v, 0, 0], [u2, v, 0, 0], [u, v2, 0, 0], [u2, v2, 0, 0]);
  }
}

/** Costillas (medios). */
function ribs(add: Add) {
  const N = 96, M = 14;
  for (let i = 0; i < N; i++) for (const s of [1, -1]) for (let j = 0; j < M; j++) {
    const u = (i / N) * TAU, h = s * (j / M + 1e-4), h2 = (s * (j + 1)) / M;
    quad(add, [u, h, -1, i], [u, h, 1, i], [u, h2, -1, i], [u, h2, 1, i]);
  }
}

/** Púas (agudos). */
function spikes(add: Add) {
  const N = 1900;
  for (let i = 0; i < N; i++) {
    const u = (i / N) * TAU;
    add(u, 0, -1, i);
    add(u, 0, 1, i);
    add(u, 1, 0, i);
  }
}

type Draw = (seconds: number, voice: Reading, light: boolean) => void;

function createDraw(canvas: HTMLCanvasElement, gl: WebGL2RenderingContext): Draw {
  const scene = program(gl, VS, FS), glass = program(gl, VQ, FQ);
  const meshes = [mesh(gl, ribbon), mesh(gl, ribs), mesh(gl, spikes)];
  let W = 0, H = 0, D = 1;
  let texture: WebGLTexture | null = null, resolve: WebGLFramebuffer | null = null, msaa: WebGLFramebuffer | null = null;
  let buffers: WebGLRenderbuffer[] = [];

  function resize() {
    const r = canvas.getBoundingClientRect(), density = Math.min(devicePixelRatio || 1, 2);
    const w = Math.round(r.width * density), h = Math.round(r.height * density);
    if (!w || !h || (w === W && h === H)) return;
    W = canvas.width = w;
    H = canvas.height = h;
    D = density;
    gl.deleteTexture(texture);
    gl.deleteFramebuffer(resolve);
    gl.deleteFramebuffer(msaa);
    buffers.forEach((b) => gl.deleteRenderbuffer(b));
    texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.texStorage2D(gl.TEXTURE_2D, Math.floor(Math.log2(Math.max(W, H))) + 1, gl.RGBA8, W, H);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T]) gl.texParameteri(gl.TEXTURE_2D, k, gl.CLAMP_TO_EDGE);
    resolve = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, resolve);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
    msaa = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, msaa);
    buffers = ([[gl.RGBA8, gl.COLOR_ATTACHMENT0], [gl.DEPTH_COMPONENT24, gl.DEPTH_ATTACHMENT]] as const).map(([format, at]) => {
      const b = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, b);
      gl.renderbufferStorageMultisample(gl.RENDERBUFFER, 4, format, W, H);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, at, gl.RENDERBUFFER, b);
      return b;
    });
  }

  return (t, voice, light) => {
    resize();
    if (!W) return;
    const claro = light ? 1 : 0;
    const pitch = clamp(voice.pitch), level = clamp(voice.level);
    const low = clamp(1 - 2 * pitch), high = clamp(2 * pitch - 1), mid = 1 - low - high;
    const S = Math.min(W / 5.5, H / 3.25) * (1 - 0.1 * (1 - low)); // deja sitio a las puntas
    gl.viewport(0, 0, W, H);
    gl.bindFramebuffer(gl.FRAMEBUFFER, msaa);
    gl.clearColor(0, 0, 0, 0);
    gl.depthMask(true);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    scene.use();
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.uniform1f(scene.at("t"), t);
    gl.uniform1f(scene.at("claro"), claro);
    gl.uniform1f(scene.at("level"), level);
    gl.uniform1f(scene.at("verde"), voice.green);
    gl.uniform2f(scene.at("scale"), (2 * S) / W, (2 * S) / H);
    gl.uniform1f(scene.at("cy"), 0.12);
    for (const [kind, weight] of [[2, high], [1, mid], [0, low]]) {
      if (weight < 0.01) continue;
      if (kind) gl.enable(gl.DEPTH_TEST);
      else gl.disable(gl.DEPTH_TEST);
      gl.uniform1i(scene.at("kind"), kind);
      gl.uniform1f(scene.at("w"), weight);
      gl.bindVertexArray(meshes[kind].vao);
      gl.drawArrays(gl.TRIANGLES, 0, meshes[kind].n);
    }
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, msaa);
    gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, resolve);
    gl.blitFramebuffer(0, 0, W, H, 0, 0, W, H, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    gl.bindTexture(gl.TEXTURE_2D, texture);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.disable(gl.BLEND);
    gl.disable(gl.DEPTH_TEST);
    glass.use();
    gl.uniform2f(glass.at("res"), W, H);
    gl.uniform1f(glass.at("claro"), claro);
    gl.uniform1f(glass.at("dpr"), D * clamp(W / D / 918 - 1) * 0.6 + D); // canales proporcionales al tamaño
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}

/** Dibuja la banda en el lienzo. Sin WebGL2 no hace nada y la página sigue igual. */
export function startMobius(canvas: HTMLCanvasElement, voice: (now: number) => Reading) {
  const gl = canvas.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false });
  if (!gl) return;
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let draw: Draw | null = null;
  let frame = 0;
  let painted = "";

  const isLight = () => document.documentElement.dataset.tema === "claro";
  /** Con movimiento reducido la banda no se mueve, pero se pone verde igual. */
  const drawStill = (green: number) => {
    draw?.(1, { ...CALM, green }, isLight());
  };
  const loop = (now: number) => {
    const reading = voice(now);
    if (still.matches) {
      const next = reading.green.toFixed(2);
      if (next !== painted) drawStill(reading.green);
      painted = next;
    } else {
      draw?.(now / 1000, reading, isLight());
    }
    frame = requestAnimationFrame(loop); // el navegador lo pausa con la pestaña oculta
  };
  const run = () => {
    cancelAnimationFrame(frame);
    painted = "";
    frame = requestAnimationFrame(loop);
  };
  const build = () => {
    try {
      draw = createDraw(canvas, gl);
      run();
    } catch (err) {
      console.warn("No se pudo dibujar la banda:", err);
    }
  };

  canvas.addEventListener("webglcontextlost", (e) => {
    e.preventDefault(); // permite recuperarlo
    cancelAnimationFrame(frame);
    draw = null;
  });
  canvas.addEventListener("webglcontextrestored", build);
  still.addEventListener("change", run);
  new ResizeObserver(() => (painted = "")).observe(canvas);
  new MutationObserver(() => (painted = "")).observe(document.documentElement, { attributeFilter: ["data-tema"] });
  build();
}
