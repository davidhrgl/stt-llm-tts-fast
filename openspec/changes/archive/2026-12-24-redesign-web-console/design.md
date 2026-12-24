# Design

## Context

Motivación y alcance en `proposal.md`; comportamiento en `specs/web-console/spec.md`.

- El frontend es Vite + TypeScript sin framework: `index.html`, `src/main.ts` (DOM y sesión), `src/catalog.ts` (lógica pura con pruebas) y `src/style.css`.
- La maqueta v4 es HTML, CSS y JS sin dependencias, y usa los mismos `id` que la interfaz actual en `toggle`. El resto de los elementos hay que enlazarlos.
- La maqueta es una simulación: textos fijos, sesión con temporizador y banda en bucle de demostración. Nada escucha audio.
- El transporte usa `WavMediaManager` para no descargar código de Daily. Ese media manager no emite niveles de audio (solo lo hace `DailyMediaManager`).

## Goals / Non-Goals

**Goals:**

- Portar la v4 con la mínima reinterpretación: se parte de su CSS y su shader, no se reescriben.
- Mantener intacta la lógica de sesión, catálogo y métricas que ya funciona.

**Non-Goals:**

- Introducir un framework, Tailwind o una biblioteca 3D.
- Medir el tono musical de la voz: basta un movimiento creíble entre graves y agudos.

## Decisions

### 1. Portar la maqueta, no el HTML regenerado por Stitch

`estilos.css` pasa a `src/style.css` y el marcado de `v4.html` a `index.html`, sin datos de ejemplo. El diseño aprobado se terminó a mano y Stitch solo guarda una copia. Alternativa descartada: descargar el HTML de Stitch, que es la misma página comprimida en un archivo y más difícil de mantener.

`design/stitch/` queda como referencia y no se importa desde el frontend.

### 2. Colores como variables semánticas

Se conservan las variables de la maqueta, con `data-tema` en `<html>`. Valores principales:

| Uso | Variable | Oscuro | Claro |
|---|---|---|---|
| Fondo | `--fondo` | Navy `#071A52` | Hielo `#EEF2FF` |
| Texto | `--texto` | Hielo `#EEF2FF` | Navy `#071A52` |
| Panel (barra, cabecera, conversación) | `--panel` | `rgba(3,14,51,.42)` | `rgba(255,255,255,.46)` |
| Tarjeta | `--tarjeta` | `rgba(16,38,108,.46)` | `rgba(255,255,255,.62)` |
| Cifras | `--cifra` | Lima `#A7FF83` | Navy `#071A52` |
| Total destacado | `--activo` / `--sobre-activo` | Lima / Navy | Navy / Lima |
| Acción, foco, silenciado | `--violeta` | `#9D7BFF` con texto Navy | igual |
| Mensaje del usuario | `--yo` | violeta al 26 % | violeta al 30 % |
| Mensaje del agente | `--bot` | hielo al 7 % | blanco al 85 % |

Las cinco fugas de luz (`--f1` a `--f5`: dos moradas, una lima y dos verdes) son degradados radiales en `body::before`. Blur de 36 px en los paneles y 18 px en el micrófono. Tarjetas con radio de 24 px, selectores de 12 px y botones en píldora. Títulos en Bold con interletrado de −5 %.

El resto de los valores se toma de `estilos.css`; no se repiten aquí para que no haya dos versiones.

### 3. Tema aplicado antes de pintar

Un script corto en `<head>` fija `data-tema` con lo guardado en `localStorage` (`tema`) o la preferencia del sistema, como en la maqueta. Si se hiciera en `main.ts`, que se carga después, se vería un parpadeo. `src/theme.ts` gestiona el botón y sigue los cambios del sistema mientras no haya elección guardada.

### 4. Tipografía e iconos locales

- **IBM Plex Mono:** paquete `@fontsource/ibm-plex-mono`, pesos 300, 400, 500 y 700, subconjunto latino. Vite sirve los archivos.
- **Iconos:** seis SVG en línea (`graphic_eq`, `mic`, `mic_off`, `light_mode`, `dark_mode` y `warning`, este último para el motivo de no disponible) de Material Symbols. La fuente completa de iconos pesa mucho para seis glifos y, si falla, muestra el nombre del icono como texto.

### 5. La banda: mismo shader, entrada distinta

`mobius.js` pasa a `src/mobius.ts` con los mismos shaders, colores y geometría. Cambios:

- Exporta `createMobius(canvas)`, que devuelve `set({ pitch, level })`, en lugar de `window.mobius`.
- Se elimina el bucle de demostración: sin datos, `pitch` es 0 y `level` 0,15 (la calma de la maqueta).
- Si no hay WebGL2 o falla la compilación, devuelve un objeto que no hace nada y la página sigue.
- Deja de dibujar cuando la pestaña no se ve y se recupera si se pierde el contexto gráfico.

No se usa Three.js: el código ya funciona sin él.

### 6. Análisis del audio en el navegador

`src/voice-level.ts` conecta la pista remota del agente (la que ya llega en `onTrackStarted`) a un `AnalyserNode` de Web Audio. No se conecta a la salida: el sonido lo sigue reproduciendo el `<audio>` actual, y así no se oye doble. En cada fotograma:

1. Calcula la energía en tres zonas: 20–250 Hz, 250–2000 Hz y 2000–12000 Hz, los rangos que usaba la maqueta.
2. `level` es el volumen (RMS) normalizado, con un umbral de silencio.
3. `pitch` (0 a 1) es la media ponderada de las zonas (0, 0,5 y 1). Los agudos de la voz llevan mucha menos energía, así que cada zona tiene una ganancia que se ajusta con las voces reales.
4. Suaviza: subida rápida (~60 ms) y bajada lenta (~250 ms), para que no tiemble y vuelva a la calma con suavidad.

El cálculo es una función pura que recibe los datos del analizador, y se prueba con Vitest. El `AudioContext` se crea al pulsar «Iniciar conversación» (los navegadores exigen un gesto) y se cierra al terminar.

Ganancias elegidas: graves 2,5, medios 0,6 y agudos 4. Reparto del tiempo por forma, con una frase de unos 8 s de cada voz analizada fuera del navegador:

| Voz | Cinta | Costillas | Púas |
|---|---|---|---|
| Piper es | 10 % | 72 % | 18 % |
| Piper en | 12 % | 73 % | 15 % |
| Kokoro es | 3 % | 89 % | 8 % |
| Kokoro en | 7 % | 81 % | 11 % |
| Supertonic es | 17 % | 77 % | 6 % |
| Supertonic en | 17 % | 77 % | 6 % |

Alternativas descartadas: que el backend mande los niveles (cambia la API y añade retraso) y `DailyMediaManager` (descarga código de internet y solo da volumen, no tono).

### 7. Aviso de voz a partir de eventos

Una función pura `voiceNotice(status, botSpeaking, muted)` decide el texto. `botSpeaking` viene de `onBotStartedSpeaking` y `onBotStoppedSpeaking`, no del volumen, para que no cambie en las pausas entre frases. Prioridad: sin sesión o conectando, luego agente hablando, luego silenciado y por último escuchando.

### 8. Silenciar con el cliente de Pipecat

El botón llama a `client.enableMic(false | true)`, que en el transporte detiene el envío y avisa al backend del estado de la pista. Hay que comprobar qué ocurre si se silencia a mitad de una frase: el detector de voz del backend podría quedarse esperando el final del turno. Si pasa, se corrige en la interfaz (enviar silencio en vez de cortar la pista), sin tocar el backend.

Comprobado: no hace falta. Al silenciar, el navegador sigue enviando silencio, el detector cierra el turno y el agente responde a lo dicho hasta entonces.

### 9. Selectores nativos con estilo

Se mantiene `<select>`: funciona con teclado, en móvil y con lector de pantalla. Donde el navegador admite `appearance: base-select` se ve el menú de la guía de marca; en los demás, el del sistema. `fillSelect` hoy usa `replaceChildren` sobre el `<select>`, lo que borraría el `<button><selectedcontent>` que necesita ese estilo: debe reemplazar solo las `<option>`.

Las opciones no disponibles siguen deshabilitadas con su motivo, y bajo cada selector se muestra la licencia completa del catálogo, con sus condiciones. La maqueta las abrevia, pero `model-catalog` exige nombrarlas.

### 10. Estados que la maqueta no dibuja

La v4 solo muestra sesión lista, conectando y desconectada, con datos. Se completa con piezas de la guía de marca:

| Caso | Solución |
|---|---|
| Estado «Error» | Etiqueta sólida con los colores de texto y fondo invertidos; la paleta no tiene rojo |
| Mensaje de error | Bloque «Aviso» de la guía, bajo la cabecera, con el punto violeta |
| Opción elegida no disponible | El motivo sustituye a la licencia, con un icono de aviso y no solo con color |
| Conversación vacía | Texto suave: «Inicia una sesión y habla cuando el estado diga «Lista».» |
| Sin turnos | «–» en las tarjetas, «Mediana de la sesión (0)» y tabla solo con cabecera |
| Sesión lista, agente callado | Aviso «Escuchando» |

La combinación en uso se muestra al pie de la conversación con el nombre del catálogo sin el paréntesis, como en la maqueta.

### 11. Orden de lectura

El DOM sigue el orden de la maqueta y cada ancho solo recoloca las áreas de la rejilla. Puntos de corte: 700, 1100, 1700, 2300, 2500 y 3000 px. En móvil la conversación queda entre la banda y las medianas en pantalla, aunque va al final del DOM; es aceptable porque el panel no se usa para navegar.

## Risks / Trade-offs

- [El blur y la banda a pantalla ultrawide cargan la GPU, que también usan los modelos MLX y Ollama, y podrían subir la latencia que este banco mide] → Medir la mediana con la banda activa y parada. Si sube más de un 5 %, limitar la banda a 30 fps o bajar su resolución.
- [La voz tiene pocos agudos y la banda podría quedarse casi siempre en cinta lisa] → Ajustar las ganancias por zona con Piper, Kokoro y Supertonic en los dos idiomas.
- [Silenciar a mitad de frase deja el turno abierto] → Prueba específica y plan de la decisión 8.
- [El texto sobre superficies translúcidas pierde contraste según el fondo] → Medir el contraste sobre las zonas más claras y más oscuras de las fugas de luz; si no llega a 4,5:1, subir la opacidad de la tarjeta.
- [El menú con estilo de marca no aparece en todos los navegadores] → Se acepta: el selector del sistema funciona igual.
- [Parte de la lógica actual está en `main.ts` y podría romperse al cambiar el marcado] → Cambiar primero estructura y estilos manteniendo los `id`, y añadir después banda y micrófono.

## Migration Plan

Reemplazo directo de la interfaz, sin datos que migrar. Para volver atrás basta con revertir el commit: el backend no cambia.
