# Design

## Context

Motivación en `proposal.md`. Lo que condiciona el diseño, revisado en el código y en Pipecat 1.18:

- **STT:** todos trabajan por segmentos (`SegmentedSTTService`): transcriben al terminar de hablar y nunca emiten parciales. `main.ts` ya recibe `onUserTranscript` con `final`, pero ignora los que no son definitivos.
- **Agente:** `onBotOutput` da cada frase con un `segment_id`. `"new"` llega al empezar a sintetizarla, a veces mientras aún suena la anterior, y `"completed"`, detrás de su audio. `"in-progress"` (palabra a palabra) solo existe con TTS que dan marcas de tiempo, y ninguno del catálogo las da. Hoy la interfaz pinta la frase entera con `"new"`.
- **Métricas:** cada turno ya llega con las cinco medidas. Solo el total tiene meta (`GOAL_MS`).
- **Clonación:** el modelo está fijo en `QWEN3_TTS_REPO` y la interfaz no lo menciona. La voz guardada es independiente del motor (audio y transcripción).

**Medido el 29-12-2026** en este equipo (M1 Pro), sin LLM ni sesión en marcha, con un audio de prueba en español; mediana de 3:

| STT | 2 s de audio | 4 s | 8 s | 12 s |
|---|---|---|---|---|
| cohere-nano | 48 ms | 68 ms | 123 ms | 178 ms |
| parakeet-v3 | 131 ms | 113 ms | 235 ms | 340 ms |
| ribbon-1 (CPU) | 88 ms | 157 ms | 271 ms | 423 ms |
| qwen3-asr-0.6b | 80 ms | 128 ms | 273 ms | 462 ms |
| whisper-small (CPU) | 1117 ms | 805 ms | 1010 ms | 11113 ms |

Retranscribir lo dicho cada segundo es viable con los cuatro primeros y no con Whisper. No se midieron Orukeet (misma arquitectura que Parakeet), Qwen3-ASR 1.7B ni Whisper turbo.

## Goals / Non-Goals

**Goals:**

- Que el dictado no empeore la latencia: la transcripción definitiva manda siempre.
- Una sola lógica de escritura para el usuario y el agente, probada sin DOM.
- Que añadir un modelo de clonación sea registrar una entrada en el backend.

**Non-Goals:**

- Un STT de streaming real (con estado entre fragmentos).
- Una interfaz común para motores de clonación distintos: se definirá cuando haya un segundo.

## Decisions

### 1. Parciales: retranscribir el segmento abierto

`LocalSegmentedSTTService` lanza, mientras la VAD indica voz, una transcripción de lo acumulado y emite un `InterimTranscriptionFrame`, que Pipecat ya entrega al navegador como `final: false`.

- Primer parcial tras 1 s de voz: con menos, Cohere inventa texto. Después, uno cada 700 ms.
- Nunca hay dos a la vez: si el anterior no terminó, se salta.
- Pasados 12 s de segmento se dejan de calcular; el texto queda como está hasta el definitivo.
- Se emite solo si el segmento sigue abierto. Es obligatorio, no cosmético: la estrategia de fin de turno de Pipecat trata un provisional como «falta texto por llegar», y uno que llegue después del definitivo retrasaría la respuesta.
- Un fallo se registra en el log y no genera `ErrorFrame`.

El provisional no llega al LLM, porque el agregador de usuario lo descarta, y no abre turnos, porque aquí solo los abre la VAD.

- *Mensaje propio en lugar del frame estándar:* evita el cuidado con el orden, pero duplica un mecanismo que el cliente ya entiende.
- *Un segundo STT rápido solo para dictar junto a Whisper:* mostraría un texto y respondería a otro, y suma memoria.
- *Reconocimiento de voz del navegador:* puede enviar el audio a servidores externos; incumple el funcionamiento local.

### 2. Qué STT dicta en vivo

Un campo `supports_partials` en cada opción, visible en `GET /models` para que la interfaz sepa qué mostrar. Verdadero en los seis STT por segmentos propios; falso en Whisper. Si el TTS es una voz clonada y el STT usa MLX no se activa: comparten hilo y ya se pierden turnos con esa combinación. Ribbon 1, en CPU, sí puede.

Qwen3-ASR 1.7B solo se marca si la tarea 1.4 confirma que no retrasa la respuesta.

### 3. Escritura progresiva en la interfaz

`src/dictation.ts`, sin DOM: recibe el texto objetivo y la hora, y devuelve cuánto mostrar. Lo pinta un único `requestAnimationFrame`, activo solo mientras quede texto. Avanza por tiempo transcurrido, no por fotogramas, para no atrasarse con la pestaña en segundo plano.

- **Usuario:** al llegar un parcial conserva el prefijo común con lo mostrado, corrige lo que cambió y escribe el resto. El definitivo termina en menos de 1 s, sea cual sea su largo.
- **Agente:** una cola de frases por `segment_id`. Escribe a 15 caracteres por segundo, un ritmo de habla normal, y no empieza una frase hasta que llega el `"completed"` de la anterior. Ese aviso también completa al instante lo que falte. El ritmo se ajusta con la duración real de las frases ya dichas, porque cada voz habla a una velocidad.
- **Marcas por palabra:** si un TTS futuro envía `"in-progress"`, se usa su `accumulated_text`.
- **Interrupción:** se vacía la cola y el mensaje queda en lo mostrado, que se aproxima a lo que se oyó.
- **Accesibilidad:** el texto animado va con `aria-hidden` y el mensaje completo se escribe en una zona `aria-live` al terminar. La lista deja de ser `aria-live`.

- *`onBotLlmText`, token a token:* más simple, pero escribe a la velocidad del LLM, muy por delante de la voz, y Pipecat lo marca como obsoleto.

### 4. Gráfico: cinco gráficas pequeñas en SVG propio

Una por medida, con el mismo eje de turnos. En la tarjeta «Latencia por turno», encima de la tabla, que queda como detalle exacto y alternativa accesible.

- **Una barra por turno** desde cero, con la línea objetivo discontinua y su valor escrito. Las que la superan llevan el violeta y una trama; las demás, el color de «en meta».
- **Escala propia** en cada gráfica, de 0 al mayor entre el doble del objetivo y el valor más alto visible. Con una escala común, el primer token (~150 ms) no se leería junto a un total de 2 s.
- La lógica (ventana de 20 turnos, escala, huecos) va en `src/latency-chart.ts` y se prueba con Vitest.

- *Una sola gráfica con cuatro líneas:* con cuatro objetivos cruzados no se sabe qué línea se compara con cuál.
- *Barras apiladas hasta el total:* fin de turno y STT ocurren en paralelo; sumarlos sería falso.
- *Biblioteca de gráficos:* demasiado peso para barras y una línea.

### 5. Objetivos por componente

| Medida | Objetivo | Referencia (cohere-nano + Piper, es) |
|---|---|---|
| Fin de turno | 350 ms | 337 ms |
| STT | 350 ms | 336 ms |
| Primer token | 150 ms | 150 ms |
| Primer audio | 300 ms | 296 ms |
| **Total** | **800 ms** | 781 ms |

Cuadran con la meta: el mayor entre fin de turno y STT, más el primer token y el primer audio, da 800 ms. Son exigentes pero ya alcanzados en este equipo. Con Whisper, el fin de turno y el STT saldrán siempre por encima (~900 ms): es justo lo que el gráfico debe enseñar. Van en `catalog.ts`, donde ya está `GOAL_MS`.

### 6. Modelos de clonación

`registry.py` gana la lista `CLONING_MODELS` con `id`, nombre, licencia, idiomas, repositorio y comprobación. `Voice` gana `model`, con el valor por defecto si `voice.json` no lo trae, así que no hay que migrar nada. `cloned_voice_check`, la fábrica de TTS y `speak_with_voice` toman el repositorio del modelo de la voz.

El modelo se guarda **en la voz**, no en cada generación: así suena igual en «Generar audio» y en la conversación, y `POST /session` no cambia.

- *Selector en «Generar audio»:* permite comparar modelos más rápido, pero deja sin definir cuál usa la conversación. Con esta decisión se compara editando la voz.

El candidato más cercano es Qwen3-TTS 1.7B Base: mismo código, pero 3,1 GB y más lento. Se descartó antes por memoria junto al LLM; podría servir solo para generar audio suelto.

### 7. Clonación adaptable

Rejilla con áreas y cortes en 800 y 1700 px, sin el `max-width` actual. La lista de voces usa `repeat(auto-fill, minmax(min(100%, 320px), 1fr))`, que se adapta a su columna sin más cortes. El tamaño táctil se aplica con `pointer: coarse`.

## Risks / Trade-offs

- [Un parcial en curso ocupa el hilo cuando llega el definitivo y lo retrasa] → Como mucho, lo que dura un parcial (hasta ~0,46 s con 12 s de audio). La tarea 1.4 compara `stt_ms` con y sin parciales: si la mediana sube más de 50 ms, se espacian o se acorta el límite de 12 s.
- [Los parciales compiten por la GPU con el LLM o los subagentes] → Solo se calculan mientras habla el usuario; se mide con una tarea en curso.
- [Los parciales cambian de palabra al corregirse] → Se conserva el prefijo común; es lo propio de un dictado.
- [El ritmo del agente es estimado] → Se corrige en cada frase; el desfase máximo es el de una frase.
- [El STT por defecto no dicta en vivo] → La interfaz lo indica. Cambiar el valor por defecto es otra decisión y queda fuera.
- [El gráfico añade altura en ultrawide de 1080 px] → La tabla se desplaza dentro de su tarjeta.

## Migration Plan

Todo es aditivo. Para volver atrás basta con revertir el código, con una salvedad: la versión actual no sabe leer un `voice.json` con el campo `model`, así que habría que quitarlo de las voces creadas o editadas después del cambio.
