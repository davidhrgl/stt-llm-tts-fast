# Backend: stt-llm-tts-fast

API en FastAPI + pipeline de voz con Pipecat (VAD → fin de turno → STT → LLM → TTS), todo local y en CPU.

> Para levantar backend e interfaz juntos usa `./start-dev.sh` en la raíz del repositorio. Esta guía es para el backend por separado.

## Requisitos

- [uv](https://docs.astral.sh/uv/) (instala Python 3.12 por su cuenta).
- [Ollama](https://ollama.com) en marcha, atendiendo dos peticiones a la vez (`OLLAMA_NUM_PARALLEL=2 ollama serve`; ver [Tareas en segundo plano](#tareas-en-segundo-plano)), con los modelos:
  ```bash
  ollama pull qwen3:4b-instruct
  ```
  ```bash
  ollama pull qwen3:1.7b
  ```
- Voces de Piper en `models/piper/` (archivos `.onnx` y `.onnx.json`), desde [rhasspy/piper-voices](https://huggingface.co/rhasspy/piper-voices):
  - `es_MX-claude-high` (`es/es_MX/claude/high/`)
  - `en_US-amy-medium` (`en/en_US/amy/medium/`)
- Modelos de STT y TTS descargados (Whisper, Qwen3-ASR, Parakeet, Cohere Transcribe, Orukeet y Qwen3-TTS van a la caché de Hugging Face; Kokoro a `models/kokoro/`, Supertonic a `models/supertonic/` y Ribbon 1 a `models/ribbon/`). Todo junto son unos 16 GB:
  ```bash
  uv run python -m scripts.download_models
  ```
  Para bajar solo algunos: `--only whisper-small kokoro` (nombres: `whisper-small`, `whisper-turbo`, `qwen3-asr-0.6b`, `qwen3-asr-1.7b`, `parakeet-v3`, `cohere-nano`, `orukeet`, `ribbon-1`, `kokoro`, `supertonic`, `qwen3-tts`). Una opción sin descargar aparece en la interfaz como no disponible, con este comando como motivo.
- Cohere Transcribe y Orukeet son conversiones a MLX hechas por terceros: el script baja una revisión fijada (`HF_REVISIONS` en `app/registry.py`) y solo esa cuenta como descargada. El archivo de Ribbon 1 se extrae solo si su SHA-256 es el publicado.
- Para los STT Qwen3-ASR, Parakeet, Cohere Transcribe y Orukeet, y para las voces clonadas: un Mac con Apple Silicon (corren con MLX en la GPU). En otra máquina aparecen como no disponibles y el resto del catálogo funciona igual.

### Modelos del catálogo

| id | Tipo | Motor | Idiomas | Requisito |
|---|---|---|---|---|
| `whisper-small` (por defecto) | STT | faster-whisper, int8, CPU | es, en | — |
| `whisper-turbo` | STT | faster-whisper large-v3-turbo, int8, CPU | es, en | — |
| `qwen3-asr-0.6b` | STT | Qwen3-ASR con `mlx-qwen3-asr` | es, en (idioma forzado) | Apple Silicon |
| `qwen3-asr-1.7b` | STT | Qwen3-ASR con `mlx-qwen3-asr` | es, en (idioma forzado) | Apple Silicon |
| `parakeet-v3` | STT | Parakeet TDT 0.6B v3 con `parakeet-mlx` | es, en (detecta el idioma solo) | Apple Silicon |
| `cohere-nano` | STT | Cohere Transcribe 2 Nano con `mlx-audio` | es, en (idioma forzado) | Apple Silicon |
| `orukeet` | STT | Orukeet 0.6B (derivado de Parakeet v3) con `parakeet-mlx` | es, en (detecta el idioma solo) | Apple Silicon |
| `ribbon-1` | STT | Ribbon 1 con `sherpa-onnx`, int8, CPU | es, en (detecta el idioma solo) | — |
| `qwen3-1.7b` | LLM | Ollama; no admite tareas | es, en | Ollama |
| `qwen3-4b` (por defecto) | LLM | Ollama, `qwen3:4b-instruct`; admite tareas | es, en | Ollama |
| `piper-es` / `piper-en` (por defecto) | TTS | Piper, CPU | uno cada una | — |
| `kokoro` | TTS | Kokoro 82M con `kokoro-onnx`, CPU (voces `ef_dora` / `af_heart`) | es, en | — |
| `supertonic` | TTS | Supertonic 3, ONNX en CPU (voces `F1` / `F2`) | es, en | — |
| `voice-<id>` (una por voz creada) | TTS | Voz clonada: Qwen3-TTS 0.6B Base, 8 bits, con `mlx-audio` | es, en | Apple Silicon |

**STT que detectan el idioma solos:** Parakeet, Orukeet y Ribbon 1 no permiten fijar el idioma de la sesión y suelen tomar por inglés una respuesta muy corta en español (un «Sí» suelto sale como «See» o «So you»). El catálogo lo indica en el nombre.

Las licencias y sus condiciones están en [Licencias a tener en cuenta](#licencias-a-tener-en-cuenta).

## Arrancar

```bash
uv sync
```

```bash
uv run uvicorn app.main:app --port 8000
```

`GET http://localhost:8000/models` muestra el catálogo y si cada opción está disponible (con el motivo si no lo está).

## API

| Método | Ruta | Qué hace |
|---|---|---|
| `GET` | `/models` | Idiomas, opciones de `stt`/`llm`/`tts` (licencia, idiomas, disponibilidad) y valores por defecto por idioma. En los STT, `supports_partials` dice si muestran el texto mientras hablas. `cloning` trae los modelos que clonan voces |
| `POST` | `/session` | Recibe la oferta WebRTC (`sdp`, `type`) y en `requestData` el idioma y los modelos (`language`, `stt`, `llm`, `tts`, todos opcionales). Cierra la sesión anterior, carga y calienta los modelos y devuelve la respuesta WebRTC con `session_id`. Selección inválida → `422` con `{category, message}` |
| `PATCH` | `/session` | Candidatas ICE de la sesión (`pc_id`, `candidates`) |
| `GET` | `/charts/{id}.png` | Gráfico de una tarea. Están en memoria hasta que se inicia otra sesión |
| `GET` | `/voices` | Voces clonadas: `id`, `name`, `transcript`, `duration_seconds`, `created_at`, `model`, `clips` (cuántos audios la forman) |
| `POST` | `/voices` | Crea una voz con uno o varios `audio` (repite el campo, hasta 50 s en total). Formulario con `audio`, `name`, `consent=true` y, si se quiere, `transcript` (uno por audio, en el mismo orden) y `model` (id de `cloning`; `422` si no existe) |
| `PATCH` | `/voices/{id}` | Corrige `name`, `transcript` o `model` |
| `DELETE` | `/voices/{id}` | Borra la voz y sus archivos. `409` si la usa la sesión activa |
| `GET` | `/voices/{id}/reference` | WAV con el fragmento original |
| `POST` | `/voices/{id}/speech` | WAV con `text` (máximo 1000 caracteres) dicho en `language`. `409` con una sesión activa |
| `POST` | `/speech` | Lo mismo con un TTS de serie: `tts` (`piper-es`, `piper-en`, `kokoro`, `supertonic`), `text` y `language`, que la voz debe admitir |

Durante la sesión, cada turno se envía al navegador como mensaje RTVI `server-message` con `type: "turn-metrics"` y se escribe en el log como una línea `turn-metrics {...}`.

### Medidas de un turno

Todas parten de **t0**, el fin real de la voz del usuario (cuando la VAD lo confirma menos su `stop_secs`, 0,2 s por defecto):

| Medida | Desde | Hasta |
|---|---|---|
| `turn_detection_ms` | t0 | Smart Turn da el turno por cerrado |
| `stt_ms` | t0 | transcripción final |
| `llm_ttft_ms` | lo último entre fin de turno y transcripción | primer token del LLM |
| `tts_ttfb_ms` | primer token del LLM | primer audio del TTS |
| `total_ms` | t0 | el primer audio sale hacia el navegador |

`stt_ms` y `turn_detection_ms` se solapan (ocurren en paralelo), por eso no se suman.

En un turno que crea una tarea, `delegated` es `true`, `llm_ttft_ms` y `tts_ttfb_ms` van vacíos y el total llega hasta el aviso de inicio. Cuando el agente cuenta un resultado por iniciativa propia no se crea ningún turno.

## Voces clonadas

Una voz es un fragmento de 5 a 30 s y su transcripción. No se entrena ningún modelo: Qwen3-TTS recibe el fragmento como referencia en cada frase ([`app/tts_qwen3.py`](app/tts_qwen3.py)). Lo más cómodo es crearla desde el módulo **Clonación** de la interfaz. Con la API:

```bash
curl -F audio=@mi-voz.m4a -F name="Mi voz" -F consent=true http://localhost:8000/voices
```

- **Grabación:** 10–15 s en un sitio silencioso, con tono normal. Se rechaza si casi no se oye o está saturada. Formatos: WAV, MP3, M4A, WebM, OGG y FLAC, hasta 20 MB.
- **Transcripción:** sin `transcript`, se obtiene con Whisper small. Si no coincide con el audio, la voz sale peor: revísala.
- **Modelo:** cada voz guarda el suyo en `model`; las anteriores a ese campo usan `qwen3-tts-0.6b`, hoy el único. Se elige al crearla (`-F model=qwen3-tts-0.6b`) o después con `PATCH`. Si un modelo sale del catálogo, sus voces aparecen como no disponibles hasta elegir otro: no se sustituye solo.
- **Añadir un modelo:** una entrada en `CLONING_MODELS` ([`app/registry.py`](app/registry.py)), su revisión en `HF_REVISIONS` y su descarga en `scripts/download_models.py`. La interfaz lo muestra sin cambios. Tiene que funcionar con el motor de [`app/tts_qwen3.py`](app/tts_qwen3.py); si no, hace falta además un servicio propio.
- **Privacidad:** todo se guarda en `backend/voices/<id>/` (`reference.wav` y `voice.json`), fuera de git y sin cifrar. Borrar la voz elimina la carpeta. Nada sale de la máquina.
- **Permiso:** clona solo tu voz o la de alguien que lo haya autorizado. `consent=true` es obligatorio y su fecha queda guardada.
- **Generar audio:** el texto se divide por frases en trozos de hasta 200 caracteres. Cada petición carga el modelo y lo suelta: 14 s de audio tardaron 17,5 s. Los audios generados no se guardan en el servidor.

Para medir el motor con un fragmento: `uv run python -m scripts.check_voice_clone voz.m4a --text "Lo que dice" --out voices/prueba` (con `--busy`, mientras el LLM genera).

## Eco del agente

El navegador cancela el eco de los altavoces, pero Safari deja pasar ráfagas y el agente se contestaba solo. `app/echo.py` compara el micrófono con lo que el agente está diciendo y descarta lo que coincide. Se le puede seguir interrumpiendo, también cuando usa tu voz clonada; mientras habla, el micrófono va 250 ms por detrás.

Cada eco descartado se anota en el registro como `Eco del agente descartado (coherencia …, retraso …)`. Para reproducir el problema sin altavoces, el cliente de prueba puede devolver la voz del agente por el micrófono:

```bash
uv run python -m scripts.e2e_client --language es --echo -12 --wait 16 "¿Qué se puede visitar en Oaxaca?"
```

## Tareas en segundo plano

Con un LLM que admite tareas, el agente tiene una sola herramienta, `start_task`. Al llamarla:

1. El código (no el modelo) dice «Voy a revisarlo y te aviso» y la conversación sigue.
2. `TaskManager` ([`app/tasks.py`](app/tasks.py)) crea un worker de Pipecat para esa tarea. Puede haber tres a la vez, con 60 s cada una.
3. El subagente ([`app/subagent.py`](app/subagent.py)) usa el mismo modelo para elegir entre las consultas ficticias de Recursos Humanos ([`app/hr.py`](app/hr.py)) y, si se pide, crear un gráfico con seaborn ([`app/charts.py`](app/charts.py)). Cada consulta espera de 1 a 4 s para simular trabajo.
4. El resultado pasa a una cola ([`app/notices.py`](app/notices.py)) que lo entrega cuando nadie habla ni hay una respuesta pendiente durante 0,7 s. Se cuentan de uno en uno.

Las cifras no dependen del modelo: si el resumen incluye una que no está en los datos, se sustituye por frases compuestas con ellos, y la explicación del gráfico se calcula de los mismos valores que se dibujan.

Los subagentes se turnan para usar Ollama, así que la voz siempre tiene un hueco si Ollama atiende dos peticiones a la vez.

La interfaz recibe `type: "task"` con la tarea completa en cada cambio (`id`, `title`, `state`, `steps`, `summary`, `error`, `chart`) y `type: "task-notice"` justo antes de contar un resultado.

Para conectar datos reales, cambia el cuerpo de las consultas de `app/hr.py`; para añadir una, regístrala en `TOOLS` y `PARAMS`.

## Pruebas y comprobaciones

```bash
uv run pytest
```

| Script | Para qué |
|---|---|
| `uv run python -m scripts.check_imports` | Los nombres de Pipecat usados existen en la versión instalada |
| `uv run python -m scripts.check_pipeline` | Arma el pipeline en español e inglés sin conexión |
| `uv run python -m scripts.check_llm qwen3:1.7b` | Primer token del LLM < 1 s y sin `<think>` |
| `uv run python -m scripts.e2e_client --language es "Hola, ¿qué hora es?"` | Cliente WebRTC que habla con el backend en marcha usando frases sintetizadas y muestra las métricas |

## Mediciones

### Preliminares (cliente e2e con voz sintética, 2026-12-11)

Con `scripts.e2e_client` (frases de Piper enviadas por WebRTC, sin micrófono real), MacBook Pro M1 Pro, CPU:

| Combinación | Idioma | Turnos | `stt_ms` | `llm_ttft_ms` | `tts_ttfb_ms` | `total_ms` (mediana) |
|---|---|---|---|---|---|---|
| whisper-small · qwen3-1.7b · piper-es | es | 4 | ~880–950 | 145–365 | 181–245 | **~1360** |
| whisper-small · qwen3-1.7b · piper-en | en | 2 | ~870–925 | 170–277 | 98–174 | **~1260** |
| whisper-turbo · qwen3-4b · piper-es | es | 1 | ~2900 | 207 | 291 | **~3400** |

Todavía no se cumple la meta de 800 ms: domina el STT, porque Whisper transcribe el segmento entero después de que la VAD da el fin de voz. El LLM (primer token) y el TTS (primer audio) ya están por debajo de 300 ms.

### Conversación real (Chrome, micrófono, 2026-12-11)

| Combinación | Idioma | Turnos completos | Fin de turno | `stt_ms` | `llm_ttft_ms` | `tts_ttfb_ms` | `total_ms` (mediana) |
|---|---|---|---|---|---|---|---|
| whisper-small · qwen3-4b · piper-es | es | 10 de 11 | 917 | 882 | 213 | 467 | **1798** |
| whisper-small · qwen3-4b · piper-en | en | 5 de 6 | 878 | 878 | 224 | 201 | **1629** |
| whisper-turbo · qwen3-4b · piper-es | es | 3 de 4 | ~1800 | ~1800 | 197 | ~210 | **~2230** |

Pendiente: la combinación por defecto (`qwen3-1.7b`), que es la que deben medir 8.1 y 8.2.

Lo que se vio:

- **STT ~880 ms** sigue siendo lo que más pesa: es el tiempo de Whisper sobre el segmento entero, después del fin de voz.
- **TTS hasta ~950 ms** con `qwen3-4b`: Piper espera a tener la primera frase completa (unos 0,7 s de agregación de texto) y el 4B escribe frases largas. La síntesis en sí tarda ~0,1–0,2 s.
- **Turnos de 3–5 s**:
  - Cuando Smart Turn juzga «incompleta» una frase corta (por ejemplo «¡Bye!»), espera 3 s de silencio antes de cerrar el turno.
  - Un ruido o eco detectado por la VAD sin texto se cierra a los 5 s; Pipecat responde igual («¿puedes repetirme…?»).
- **whisper-turbo**: las transcripciones llegan tarde y abren turnos nuevos (`TranscriptionUserTurnStartStrategy`), que interrumpen al agente.

Ajustes aplicados después (`app/pipeline.py`):

- El turno empieza solo con voz, así que las transcripciones tardías ya no interrumpen; se suman al turno siguiente.
- Smart Turn espera como máximo 1,5 s cuando cree que la frase quedó incompleta.
- El primer fragmento de cada respuesta se corta en coma.

Comprobado con el cliente e2e: whisper-turbo ya no se interrumpe solo, y Piper recibe primero «Si la licuadora no gira,». Falta repetir la medición con micrófono.

### Integración (tareas 8.1–8.4, cliente e2e, con los ajustes de turno y TTS)

| Prueba | Combinación | Turnos | `stt_ms` | `llm_ttft_ms` | `tts_ttfb_ms` | `total_ms` (mediana) |
|---|---|---|---|---|---|---|
| 8.1 es: pausa e interrupción | whisper-small · qwen3-1.7b · piper-es | 7 de 8 | 882 | 173 | 172 | **1413** |
| 8.2 en: pausa e interrupción | whisper-small · qwen3-1.7b · piper-en | 8 de 8 | 946 | 172 | 136 | **1377** |
| 8.3 inglés en sesión es | whisper-small · qwen3-1.7b · piper-es | 3 de 3 | 1012 | 197 | 162 | **1409** |
| 8.4 combinación pesada | whisper-turbo · qwen3-4b · piper-es | 5 de 5 | 2965 | 222 | 240 | **3391** |

Comprobado:

- **Interrupción:** el agente se calla y el turno queda «incompleto»; el siguiente se atiende normal.
- **Pausa a mitad de frase** («Mañana quiero ir a | la playa…»): el agente no habla hasta terminar la idea. A veces Smart Turn cierra el turno en la pausa, pero la voz siguiente cancela esa respuesta antes del primer audio. La métrica lo anota como turno incompleto.
- **Inglés en una sesión en español:** responde en español. Whisper, forzado a español, a veces traduce la frase («Me prefiero hablar inglés»).
- **whisper-turbo:** ya no se interrumpe solo, pero tarda ~3 s por segmento y las transcripciones atrasadas se suman al turno siguiente. En CPU no compensa frente a whisper-small.

### Modelos nuevos (cambio `add-more-speech-models`, cliente e2e, 2026-12-17)

Cinco turnos por idioma, cada opción nueva con el resto por defecto (qwen3-1.7b y Piper). Medianas en ms; la columna «turno» es `turn_detection_ms`, que incluye la transcripción.

| STT | TTS | Idioma | turno | `stt_ms` | `llm_ttft_ms` | `tts_ttfb_ms` | `total_ms` |
|---|---|---|---|---|---|---|---|
| whisper-small (referencia) | piper | es | 1061 | 1030 | 115 | 124 | **1458** |
| whisper-small (referencia) | piper | en | 996 | 981 | 122 | 183 | **1346** |
| qwen3-asr-0.6b | piper | es | 387 | 369 | 103 | 182 | **679** |
| qwen3-asr-0.6b | piper | en | 489 | 407 | 137 | 203 | **804** |
| qwen3-asr-1.7b | piper | es | 563 | 562 | 99 | 203 | **888** |
| qwen3-asr-1.7b | piper | en | 647 | 559 | 107 | 182 | **949** |
| parakeet-v3 | piper | es | 447 | 439 | 117 | 196 | **871** |
| parakeet-v3 | piper | en | 337 | 334 | 117 | 190 | **664** |
| whisper-small | kokoro | es | 959 | 954 | 117 | 632 | **1964** |
| whisper-small | kokoro | en | 1699 | 1007 | 155 | 559 | **2320** |
| whisper-small | supertonic | es | 1136 | 953 | 109 | 636 | **2329** |
| whisper-small | supertonic | en | 930 | 926 | 145 | 766 | **1835** |

- **STT con MLX:** los tres bajan la transcripción de ~1 s a 0,3–0,6 s. Con qwen3-asr-0.6b o parakeet-v3 la mediana total queda por debajo de 0,9 s; es la mayor mejora del banco hasta ahora. Primera sesión con 1.7B: ~25 s de carga.
- **TTS Kokoro y Supertonic:** el primer audio tarda 0,55–0,77 s (Piper: 0,12–0,2 s) porque sintetizan la frase entera antes de entregarla. Suben el total a ~2 s.
- **Interrupciones:** con Kokoro y Supertonic el agente se calla y responde la nueva pregunta, en es y en.
- **Memoria (6.3), qwen3-asr-1.7b + qwen3-4b:** pico de ~6,5 GB en el backend más 3,2 GB de Ollama (y 1,5 GB más si qwen3:1.7b sigue cargado, Ollama lo mantiene 30 min). Cabe en 16 GB pero la máquina usa swap; la mediana total sube a ~1,45 s.
- **Fuga de memoria corregida:** MLX no devuelve la memoria de un modelo descartado, la guarda en su caché (≈8 GB tras usar 1.7B). Tras varias sesiones la máquina entraba en swap y Parakeet pasaba de 0,3 s a 2,6 s por turno. Ahora la caché se vacía tras cargar un modelo y al cerrar cada sesión (`release_mlx_memory` en `app/stt_mlx.py`); al cerrar, el backend vuelve de 6,5 GB a ~0,2 GB.
- **Chrome (6.2):** sesión real con micrófono usando qwen3-asr-0.6b · qwen3-4b · supertonic en español (más de 30 turnos completos).

### Cohere, Orukeet y Ribbon 1 (cambio `add-cohere-orukeet-ribbon-stt`, cliente e2e, 2026-12-24)

Cinco turnos por idioma con qwen3-4b y Piper. Medianas en ms.

| STT | Idioma | turno | `stt_ms` | `llm_ttft_ms` | `tts_ttfb_ms` | `total_ms` |
|---|---|---|---|---|---|---|
| whisper-small (referencia) | es | 891 | 891 | 144 | 314 | **1361** |
| whisper-small (referencia) | en | 878 | 877 | 141 | 311 | **1321** |
| cohere-nano | es | 337 | 336 | 150 | 296 | **781** |
| cohere-nano | en | 337 | 336 | 142 | 285 | **776** |
| orukeet | es | 331 | 330 | 145 | 312 | **1251** |
| orukeet | en | 330 | 329 | 140 | 285 | **898** |
| ribbon-1 | es | 322 | 313 | 144 | 310 | **897** |
| ribbon-1 | en | 339 | 338 | 148 | 460 | **947** |

- **Transcripción:** los tres bajan de ~0,9 s a ~0,33 s, sin diferencia clara entre ellos. El total varía más por el TTS y el fin de turno que por el STT: con cinco turnos, las diferencias de `total_ms` entre los tres no son concluyentes.
- **Cohere en español** se midió dos veces. La primera (total 1075 ms) coincidió con una descarga en curso, y la tabla recoge la segunda.
- **Un «Sí» suelto en una sesión** (dos por modelo): Cohere y Whisper lo transcriben bien las dos veces. Orukeet escribe «Save» las dos y Ribbon 1, «C'est.» y «Sieve». «Sí, por favor» sale bien con los cuatro.
- **Interrupciones:** con los tres el agente se calla y responde a la frase nueva.
- **Memoria del backend con qwen3-4b** (más 3,2 GB de Ollama): Orukeet ~3 GB (pico de 3,4 GB al cambiar de modelo), Ribbon 1 ~2,4 GB. Al cerrar la sesión baja a ~0,8 GB con Orukeet y a ~1,5 GB con Ribbon 1; repetir sesiones no la hace crecer.
- **Frases partidas:** una pausa corta dentro de la frase puede dar dos transcripciones («¿Cuáles?» · «La capital de Francia.»). El agente responde a la frase completa.
- **Cohere con audio muy corto:** con menos de ~0,5 s de silencio o ruido inventa texto («¿Qué pasa?», «Thank you.»). No se vio en las sesiones de prueba.
- **Interfaz:** sesión completa con cada uno en el navegador integrado, con el micrófono simulado. Falta probarlos con una voz real.

Precisión medida aparte, sin LLM en marcha: 28 frases con tres voces sintéticas, limpias y con ruido (168 audios por modelo; Whisper, 84). Error de palabras:

| STT | es | es con ruido | en |
|---|---|---|---|
| cohere-nano | 1,3 % | 2,0 % | 0,6 % |
| ribbon-1 | 2,3 % | 2,7 % | 1,6 % |
| orukeet | 3,0 % | 2,7 % | 0,9 % |
| parakeet-v3 | 3,0 % | 2,7 % | 1,2 % |
| qwen3-asr-0.6b | 3,3 % | 4,3 % | 2,5 % |
| whisper-small | 5,0 % | 7,0 % | 1,4 % |

### Voz clonada (cambio `add-voice-cloning`, cliente e2e, 2026-12-25)

Cinco turnos por fila con qwen3-4b y una voz clonada de un fragmento sintético de 14,5 s. Medianas en ms de los turnos completos.

| STT | TTS | Idioma | turno | `stt_ms` | `llm_ttft_ms` | `tts_ttfb_ms` | `total_ms` | Completos |
|---|---|---|---|---|---|---|---|---|
| whisper-small | piper-es (referencia) | es | 1046 | 1046 | 153 | 343 | **1463** | 5 de 5 |
| whisper-small | clonada | es | 1185 | 1184 | 198 | 1205 | **2681** | 5 de 5 |
| whisper-small | clonada | en | 1137 | 1137 | 167 | 1259 | **2772** | 5 de 5 |
| parakeet-v3 | clonada | es | 817 | 815 | 210 | 1836 | **3131** | 3 de 5 |

- **Combinación recomendada: `whisper-small`.** Los STT de MLX comparten hilo y GPU con la síntesis: con Parakeet se perdieron turnos en español y, en inglés, no se completó ninguno de cuatro. No se midieron los demás STT de MLX.
- **Primer audio:** ~1,2 s, unos 0,9 s más que Piper. Aislada, la síntesis tarda 0,5 s; en la conversación compite por la GPU con el LLM, que sigue escribiendo la respuesta.
- **Memoria del backend** (más Ollama): con Whisper, 3,3 GB entre frases y picos de 5,6 GB; con Parakeet, picos de 8,6 GB. Tras generar un audio suelto vuelve a menos de 1 GB. En 16 GB el sistema usa swap: conviene cerrar otras aplicaciones.
- **Interrupción:** el agente se calla y responde a la frase nueva.
- La fila en inglés con Whisper y la de Parakeet en inglés son anteriores a vaciar la memoria de MLX tras cada frase; las demás de la voz clonada, posteriores.
- El usuario aprobó el resultado con su voz real; estas medidas son de la voz sintética.

### Transcripción parcial (cambio `improve-console-live-feedback`, cliente e2e, 2026-12-29)

Mientras hablas, los STT rápidos transcriben lo que llevas dicho cada 0,7 s para mostrarlo; el LLM no lo recibe. Cinco turnos por fila, en español, con qwen3-4b y piper-es. Medianas en ms.

| STT | `stt_ms` con | `stt_ms` sin | `total_ms` con | `total_ms` sin |
|---|---|---|---|---|
| cohere-nano | 318 | 491 | 1043 | 1182 |
| parakeet-v3 | 382 | 1027 | 1277 | 1639 |
| ribbon-1 | 426 | 381 | 1127 | 1002 |
| qwen3-asr-1.7b | 1122 | 2449 | 1763 | 3084 |
| cohere-nano, con una tarea en segundo plano (3 turnos) | 293 | 364 | 1081 | 1164 |

- No encarecen el STT más de 50 ms: el peor caso es Ribbon, que corre en CPU (+45).
- Los de MLX salen más rápidos con parciales. No se investigó la causa y hay una sola ronda por fila, siempre con parciales primero: léelo como «no empeora», no como una mejora garantizada.
- Whisper no los usa (tarda ~1 s por transcripción). Con una voz clonada se desactivan en los STT de MLX, que comparten GPU con ella.

## Problemas conocidos

- **Voz clonada con un STT de MLX:** comparten hilo y GPU, y se pierden turnos. Con Parakeet se completaron 3 de 5 en español y ninguno de 4 en inglés. Orukeet, Qwen3-ASR y Cohere Transcribe usan la misma GPU y no se midieron. Con la voz clonada, usa `whisper-small`.
- **Whisper inventa frases cortas:** en algunas sesiones de prueba aparecieron turnos de usuario que el cliente no envió («Wait one more thing», «¡Espera! Otra cosa»), tras una interrupción. Es una alucinación conocida de Whisper con audio casi en silencio; no se vio con Qwen3-ASR ni Parakeet.
- **ICE intermitente con el cliente de prueba (aiortc):** en 2 de ~9 sesiones la conexión WebRTC tardó ~30 s o no llegó a conectar. Pipecat cierra a los 60 s y la sesión se libera sola. Falta comprobar si pasa también en Chrome o Safari.
- **Sin internet (8.5, no pasó):** ni el backend ni la interfaz abren conexiones fuera de la máquina. Sin Wi-Fi la máquina se queda sin direcciones de red y aioice descarta `127.0.0.1`, así que WebRTC no conectaba (la interfaz se quedaba en «Conectando…»). El backend ahora ofrece también `127.0.0.1` (`app/ice.py`) y registra las candidatas que manda el navegador («Candidatas ICE del navegador: …»). Probado con Wi-Fi apagado: el backend responde, pero Chrome no manda ninguna candidata (no hay `PATCH /session`). Chrome no usa la interfaz de loopback para WebRTC. Tampoco funcionó abriendo otro Chrome con `open -na "Google Chrome" --args --user-data-dir="$HOME/.chrome-banco-voz" --allow-loopback-in-peer-connection --disable-features=WebRtcHideLocalIpsWithMdns http://localhost:5173`. Con Wi-Fi conectado a un router sin salida a internet debería funcionar, porque hay dirección de red local (sin comprobar). El cliente e2e simula una máquina sin red con `--loopback-only`.
- **Navegador integrado de Claude:** bloquea el micrófono. Desde que la interfaz usa `WavMediaManager`, la conexión sí se completa, así que se puede probar simulando el micrófono con un audio.
- **El cliente JS de Pipecat descargaba código de Daily:** el media manager por defecto (`DailyMediaManager`) baja un archivo de `c.dailywebrtc.net` al conectar, y sin internet la sesión fallaba con «Failed to load call object bundle». La interfaz ahora usa `WavMediaManager`, que es local; está comprobado que una sesión completa solo hace peticiones a `localhost`.

## Licencias a tener en cuenta

- `PiperTTSService` corre Piper en el mismo proceso (`piper-tts`, **GPL-3.0**). Bien para pruebas locales; antes de distribuir, valorar `PiperHttpTTSService` u otro TTS.
- Voz `es_MX-claude-high`: Apache-2.0. Voz `en_US-amy-medium`: dataset de mimic3-voices (Hi-Fi TTS), revisar antes de uso comercial.
- `qwen3:4b` en Ollama es la variante *Thinking-2507*, que siempre razona; por eso el catálogo usa `qwen3:4b-instruct` (Instruct-2507, Apache-2.0).

Modelos y paquetes añadidos en `add-more-speech-models` (revisado en las fichas de Hugging Face y en los `LICENSE` de cada paquete):

| Componente | Licencia | Condiciones |
|---|---|---|
| Qwen3-ASR 0.6B / 1.7B (pesos) | Apache-2.0 | — |
| `mlx-qwen3-asr` 0.4.4 (código) | Apache-2.0 | — |
| Parakeet TDT 0.6B v3 (pesos) | CC-BY-4.0 | Atribuir a NVIDIA. build.nvidia.com menciona además su licencia de modelos abiertos: revisar antes de uso comercial |
| `parakeet-mlx` 0.8.1 (código) | Apache-2.0 | — |
| Kokoro 82M v1.0 (pesos) | Apache-2.0 | — |
| `kokoro-onnx` 0.6.1 (código) | MIT | Usa `phonemizer` (**GPL-3.0+**) y espeak-ng (**GPL-3.0**) para fonemizar, en el mismo proceso, como Piper |
| Supertonic 3 (pesos) | OpenRAIL-M | Restricciones de uso: no suplantar a personas sin consentimiento, avisar de que el audio es sintético, entre otras |
| `supertonic` 1.3.1 (código) | MIT | Hay reportes de que Supertone cierra; los pesos se guardan en `models/supertonic/` |

Añadidos en `add-cohere-orukeet-ribbon-stt`:

| Componente | Licencia | Condiciones |
|---|---|---|
| Cohere Transcribe 2 Nano (pesos) | Apache-2.0 | — |
| `mlx-audio` 0.6.13 (código) | MIT | — |
| Orukeet 0.6B (pesos) | CC-BY-SA-4.0 | Atribuir a Oruk AI y a NVIDIA (Parakeet, CC-BY-4.0) y publicar con la misma licencia los pesos derivados |
| Ribbon 1 (pesos) | **AGPL-3.0** o licencia comercial | Si se ofrece por red un servicio con él, puede obligar a publicar el código. Para evitarlo, no descargarlo o pedir la licencia comercial |
| `sherpa-onnx` 2.0.4 (código) | Apache-2.0 | — |

Añadido en `add-voice-cloning`:

| Componente | Licencia | Condiciones |
|---|---|---|
| Qwen3-TTS 0.6B Base (pesos, conversión de `mlx-community`) | Apache-2.0 | La licencia no limita qué voz se clona; hazlo solo con permiso de su dueño |

## Pipecat: versión y nombres confirmados

Versión instalada: **Pipecat 1.18.0** (Python 3.12). Se comprueba con:

```bash
uv run python -m scripts.check_imports
```

Nombres usados y diferencias con lo previsto en `design.md` (decisión 4):

| Componente | Nombre real en 1.18 | Diferencia con el diseño |
|---|---|---|
| Transporte | `SmallWebRTCTransport`, `SmallWebRTCConnection`, `SmallWebRTCRequestHandler` | Igual. El cuerpo de la oferta es `{sdp, type, pc_id?, restart_pc?, requestData?}`; la configuración de la sesión viaja en `requestData`. Las candidatas ICE llegan por `PATCH` |
| VAD | `SileroVADAnalyzer` (+ `VADParams`) | Se configura en el **agregador de usuario** (`LLMUserAggregatorParams.vad_analyzer`), no en el transporte |
| Fin de turno | `LocalSmartTurnAnalyzerV3` vía `TurnAnalyzerUserTurnStopStrategy` | Se pasa en `UserTurnStrategies(stop=[...])`; Smart Turn v3 ya es la estrategia por defecto |
| STT | `WhisperSTTService` (faster-whisper) | Configuración con `settings=WhisperSTTService.Settings(model=..., language=...)`. En Apple Silicon el módulo exige el extra `mlx-whisper` aunque se use faster-whisper (por eso está en `pyproject.toml`) |
| LLM | `OLLamaLLMService` | Usa la API compatible con OpenAI de Ollama (`/v1`). El *thinking* de Qwen3 se apaga con `reasoning_effort: "none"` en `Settings.extra` |
| TTS | `PiperTTSService` | Corre en el mismo proceso con `piper-tts` 1.9 (GPL-3.0). Alternativa sin GPL en el proceso: `PiperHttpTTSService` |
| Contexto | `LLMContext`, `LLMContextAggregatorPair`, `LLMUserAggregatorParams` | Igual |
| Pipeline | `PipelineWorker`, `WorkerRunner` | `PipelineTask` y `PipelineRunner` siguen existiendo pero están obsoletos desde 1.3 |
| Interrupciones | Activas por defecto con las estrategias de inicio de turno | Ya no existe `allow_interruptions` |
| Métricas | `BaseObserver.on_push_frame(FramePushed)` | Igual. `VADUserStoppedSpeakingFrame` trae `stop_secs` y `timestamp` |
| Mensajes al cliente | RTVI se agrega solo en `PipelineWorker`; se envía con `worker.rtvi.send_server_message(data)` | No hace falta crear `RTVIProcessor` a mano |

Frames que usa el observador de métricas: `VADUserStartedSpeakingFrame`, `VADUserStoppedSpeakingFrame`, `UserStoppedSpeakingFrame`, `TranscriptionFrame`, `LLMTextFrame`, `TTSAudioRawFrame`, `BotStartedSpeakingFrame`, `InterruptionFrame`.
