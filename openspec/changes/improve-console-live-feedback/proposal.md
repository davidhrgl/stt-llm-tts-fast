# Proposal

## Why

La consola muestra la conversación por bloques: la frase del usuario aparece entera cuando ya terminó de hablar y la del agente, de golpe. Tampoco deja ver de un vistazo qué componente aleja cada turno de la meta, ni qué modelo clona la voz. El usuario quiere una conversación que se lea como un dictado, un gráfico de latencia con el objetivo de cada componente y un módulo de clonación más claro y adaptable.

## What Changes

- **Dictado del usuario:** mientras habla, su mensaje se va escribiendo con la transcripción parcial y se corrige con la definitiva. Solo es posible con los STT que transcriben más rápido de lo que se habla (Cohere, Orukeet, Parakeet, Qwen3-ASR y Ribbon 1).
- **Whisper:** es demasiado lento en CPU para transcribir en vivo (medido en `design.md`). Con él, la interfaz indica que está escuchando y escribe la frase de forma progresiva en cuanto llega.
- **Dictado del agente:** su respuesta se escribe al ritmo de la voz, frase a frase, y se detiene si se le interrumpe.
- **Gráfico de latencia por turno:** una gráfica por medida (fin de turno, STT, primer token, primer audio y total) que añade cada turno al llegar, con una línea en su tiempo objetivo.
- **Objetivos por componente:** fin de turno 350 ms, STT 350 ms, primer token 150 ms y primer audio 300 ms, coherentes con la meta total de 800 ms, que no cambia.
- **Modelo de clonación visible:** el módulo dice qué modelo clona, su licencia y si está listo, con un selector que se llena desde el backend. Hoy hay uno solo, Qwen3-TTS 0.6B; añadir otro no requerirá tocar la interfaz.
- **Cada voz recuerda su modelo:** se elige al crearla, se puede cambiar al editarla y se usa tanto al generar audio como en la conversación.
- **Clonación adaptable:** una columna en móvil, dos en portátil y tres en pantallas grandes, sin el ancho máximo actual de 1500 px.

Fuera de alcance:

- Añadir un segundo modelo de clonación. Cada uno exige descarga, medición y revisión de licencia, así que irá en su propio cambio.
- Cambiar el STT por defecto, que sigue siendo Whisper small.
- Resaltar la palabra exacta que suena: ningún TTS del catálogo informa del tiempo de cada palabra.
- Reducir la latencia, editar los objetivos desde la interfaz o guardar el historial entre sesiones.
- Rediseñar otras partes de «Voz».

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `web-console`: transcripción como dictado, gráfico de latencia con objetivos, modelo de clonación visible y distribución adaptable de «Clonación».
- `voice-session`: transcripción parcial mientras el usuario habla, sin alterar los turnos ni las métricas.
- `voice-cloning`: cada voz guarda el modelo que la clona.
- `model-catalog`: el catálogo incluye los modelos de clonación.

## Impact

- **Backend:** `app/stt_segmented.py` (parciales), `app/pipeline.py` (cuándo activarlos), `app/registry.py` (modelos de clonación), `app/voices.py`, `app/main.py`, `app/session.py` y `app/tts_qwen3.py` (modelo de cada voz).
- **Frontend:** `index.html`, `src/style.css`, `src/main.ts`, `src/catalog.ts`, `src/cloning.ts`, `src/voices.ts` y dos archivos nuevos, para el dictado y para el gráfico.
- **API:** solo añade campos: `cloning` en `GET /models` y `model` en las rutas de `/voices`.
- **Datos:** las voces ya creadas siguen valiendo y pasan a usar el modelo por defecto.
- **Dependencias y descargas:** ninguna.
- **Rendimiento:** los parciales gastan CPU o GPU mientras el usuario habla; el efecto en `stt_ms` se mide antes de darlo por bueno.
