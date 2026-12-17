# Design

## Context

El repositorio está vacío salvo OpenSpec: no hay código previo que respetar. La motivación está en `proposal.md` (Why) y los comportamientos exigidos en las specs `model-catalog`, `voice-session`, `latency-metrics` y `web-console`.

Restricciones que dan forma al diseño:

- Máquina: MacBook Pro M1 Pro, 16 GB de memoria unificada; todo en CPU.
- Node 26 disponible para la interfaz; el backend usa Python (Pipecat es una librería de Python).
- Pipecat cambia nombres de clases y módulos entre versiones. **Todo nombre de clase de Pipecat en este documento es un candidato a verificar** contra la versión instalada y sus ejemplos oficiales (en particular los ejemplos de _SmallWebRTC_ y los _foundational examples_), no un hecho.

## Goals / Non-Goals

**Goals:**

- Un único proceso de backend que sirva la API y orqueste el pipeline de la sesión activa.
- Que el transporte de audio quede aislado en un solo punto, para cambiarlo luego por uno telefónico sin tocar registro, pipeline ni métricas.
- Que agregar un modelo sea agregar una entrada al registro.
- Código pequeño y legible: pocos módulos, sin capas de abstracción especulativas.

**Non-Goals:**

- Optimizar la latencia más allá de lo que dan las opciones por defecto (eso lo dirá el propio banco de pruebas).
- Caché de modelos entre sesiones, colas o varios _workers_.
- Pruebas automáticas de calidad de audio o de exactitud del STT.

## Decisions

### 1. Estructura del repositorio: `backend/` y `frontend/` separados

```
start-dev.sh       # levanta API + interfaz en modo desarrollo (decisión 12)
backend/
  pyproject.toml
  app/
    main.py        # FastAPI: GET /models, POST /session, ciclo de vida
    registry.py    # catálogo: opciones STT/LLM/TTS y sus fábricas
    pipeline.py    # arma el pipeline Pipecat para una combinación
    metrics.py     # observador que calcula las métricas por turno
    session.py     # sesión activa única: crear, reemplazar, cerrar
  tests/
frontend/
  package.json     # Vite + TypeScript
  src/
```

Alternativa considerada: servir la interfaz desde FastAPI. Se descarta porque la config pide interfaz separada y así el backend queda listo para telefonía, donde no hay interfaz.

### 2. Gestión de Python con `uv`

`uv` crea el entorno, fija versiones en `uv.lock` y es rápido. Python 3.12 (compatible con Pipecat y faster-whisper). Alternativa: `pip` + `venv`, más lento y sin _lockfile_ nativo.

### 3. Registro de modelos como lista de opciones con fábrica

Cada opción es un objeto simple con:

- `id`, `category` (`stt` | `llm` | `tts`), `name`, `license`, `languages` (subconjunto de `es`, `en`), `default_for` (idiomas para los que es la opción por defecto).
- `check()` → `(available, reason)`: comprueba requisitos sin cargar el modelo (por ejemplo, Ollama responde en `localhost:11434` y tiene el modelo con `GET /api/tags`; el archivo de voz de Piper existe).
- `create(language)` → servicio de Pipecat configurado para el idioma de la sesión (código de idioma del STT, voz del TTS).

`GET /models` llama a `check()` en cada petición (es barato) y devuelve la lista, junto con `languages: [{ id: "es", name: "Español", default: true }, { id: "en", name: "English" }]`. `POST /session` valida con el mismo `check()` y comprueba que cada opción admite el idioma elegido. Alternativa: archivo YAML de configuración; se descarta por ahora porque las fábricas necesitan código y una lista en Python es más fácil de leer.

Opciones iniciales:

| Categoría | id              | Idiomas  | Defecto para | Modelo                                                                                         | Notas                         |
| --------- | --------------- | -------- | ------------ | ---------------------------------------------------------------------------------------------- | ----------------------------- |
| stt       | `whisper-small` | es, en   | es, en       | faster-whisper `small` multilingüe, int8, `language` = idioma de la sesión                     | ~0.5 GB                       |
| stt       | `whisper-turbo` | es, en   | —            | faster-whisper `large-v3-turbo`, int8, `language` = idioma de la sesión                        | más preciso, más lento en CPU |
| llm       | `qwen3-1.7b`    | es, en   | es, en       | Ollama `qwen3:1.7b`                                                                            | modo _thinking_ desactivado   |
| llm       | `qwen3-4b`      | es, en   | —            | Ollama `qwen3:4b-instruct` (Instruct-2507)                                                     | sin razonamiento (ver nota)   |

Nota: en Ollama, `qwen3:4b` es la variante *Thinking-2507*, que razona siempre aunque se pida `think: false` (emite `</think>` sin abrirlo). Por eso `qwen3-4b` usa `qwen3:4b-instruct`. `qwen3:1.7b` es híbrido y sí respeta `reasoning_effort: "none"`.
| tts       | `piper-es`      | es       | es           | Piper, voz en español (p. ej. `es_MX-claude-high` o `es_ES-davefx-medium`, a elegir al probar) | 22,05 kHz                     |
| tts       | `piper-en`      | en       | en           | Piper, voz en inglés (p. ej. `en_US-amy-medium` o `en_US-lessac-medium`, a elegir al probar)   | 22,05 kHz                     |

### 3b. Idioma fijo por sesión, no detectado

El idioma llega en `POST /session` y se fija al crear los servicios: Whisper recibe el código de idioma (sin detección automática), el LLM recibe el _prompt_ de sistema de ese idioma y el TTS usa la voz de ese idioma. Alternativa considerada: detectar el idioma en cada turno con Whisper y cambiar de voz sobre la marcha. Se descarta por ahora porque suma latencia, falla con frases cortas, exige tener dos voces cargadas a la vez y contradice la regla de configuración fija por sesión.

### 4. Servicios de Pipecat (a verificar)

Candidatos según la documentación conocida, a confirmar en la tarea de verificación:

- Transporte: `SmallWebRTCTransport` + `SmallWebRTCConnection` (extra `webrtc`).
- VAD: `SileroVADAnalyzer` (extra `silero`).
- Fin de turno: `LocalSmartTurnAnalyzerV3` (extra de Smart Turn local).
- ICE: aioice descarta `127.0.0.1`; sin red la máquina no tiene otra dirección y WebRTC no conecta. `app/ice.py` añade la candidata de loopback (navegador y backend están en la misma máquina).
- STT: `WhisperSTTService` (extra `whisper`, usa faster-whisper). Se le pasa la ruta del modelo en la caché local, no su nombre: con el nombre, faster-whisper consulta Hugging Face en cada carga, lo que rompe el funcionamiento sin internet.
- LLM: `OLLamaLLMService` (extra `ollama`), compatible con la API de OpenAI de Ollama.
- TTS: `PiperTTSService` (extra `piper`). Si la versión instalada solo habla con un servidor HTTP de Piper, se corre el servidor de Piper en local.
- Contexto y agregadores del LLM: `LLMContext` / agregadores de usuario y asistente.
- Métricas: `PipelineParams(enable_metrics=True)` y _observers_.
- Mensajes al cliente: protocolo RTVI (`RTVIProcessor` / `RTVIObserver`).

Si algún nombre no existe, se usa el equivalente de la versión instalada y se anota en el README del backend.

### 5. `POST /session` hace también la señalización WebRTC

El cuerpo lleva la oferta SDP del navegador más el idioma y la combinación: `{ sdp, type, language?, stt?, llm?, tts? }` (`language` por defecto `es`; cada modelo omitido toma el valor por defecto de ese idioma). La respuesta es `{ session_id, sdp, type }`. Así hay un solo endpoint para iniciar, como pide la config. Alternativa: `POST /session` y luego `POST /offer` aparte; añade estado intermedio sin beneficio.

Flujo:

1. Resolver el idioma y los valores por defecto, y validar la combinación con el registro, incluida la compatibilidad de idioma (4xx si falla, ver `model-catalog`).
2. Cerrar la sesión activa si existe (`session.py`).
3. Crear los servicios y calentarlos (decisión 7).
4. Crear la conexión WebRTC con la oferta, armar el pipeline y lanzarlo como tarea de `asyncio`.
5. Devolver la respuesta SDP.

Implementado (Pipecat 1.18, cliente JS 1.19): el cliente envía `{ sdp, type, pc_id, restart_pc, requestData: { language, stt, llm, tts } }`; la API acepta la selección en `requestData` o en la raíz. Si `pc_id` coincide con la sesión activa es una renegociación y no cambia los modelos. Las candidatas ICE llegan por `PATCH /session` (`{ pc_id, candidates }`).

Si la conexión WebRTC no llega a conectar, Pipecat la cierra a los 60 s (`connection_timeout_secs`) y emite la desconexión, que libera la sesión. La interfaz aplica el mismo plazo y muestra el error.

### 6. Pipeline

```
transport.input()
  → (VAD + Smart Turn en el transporte / agregador de usuario)
  → STT
  → agregador de contexto de usuario
  → LLM
  → TTS
  → transport.output()
  → agregador de contexto de asistente
```

La VAD (Silero) va en `LLMUserAggregatorParams(vad_analyzer=...)`; en Pipecat 1.18 las interrupciones están activas por defecto (ya no existe `allow_interruptions`). Un `ThinkFilter` entre LLM y TTS quita cualquier bloque `<think>` que se cuele.

Ajustes tras la primera prueba con micrófono:

- **El turno empieza solo con voz** (`VADUserTurnStartStrategy`). Pipecat también lo abría al llegar una transcripción sin turno activo. Con un STT lento (whisper-turbo), la transcripción tardía de la frase anterior abría un turno nuevo e interrumpía al agente.
- **Smart Turn v3 con `stop_secs=1.5`** (Pipecat usa 3 s): es el silencio máximo antes de cerrar el turno cuando el modelo cree que la frase quedó incompleta. Con 3 s, frases cortas como «¡Adiós!» tardaban 3,7 s.
- **Primer fragmento hacia Piper cortado en coma** (`FirstClauseTextAggregator`, a partir de 20 caracteres): Piper solo sintetiza fragmentos completos, y una primera frase larga añadía ~0,7 s. El resto de la respuesta sigue yendo por frases para conservar la entonación. Pipecat 1.18 no acepta el agregador como parámetro, así que se sustituye `tts._text_aggregator` al crear el servicio. Un _prompt_ de sistema por idioma (español e inglés, con el mismo contenido) que pide responder siempre en ese idioma, con respuestas cortas (1–2 frases) y sin markdown, porque van a voz. Los dos _prompts_ viven juntos en `pipeline.py` para mantenerlos alineados.

### 7. Calentamiento antes de declarar la sesión lista

- Whisper: cargar el modelo y transcribir 0,5 s de silencio.
- Ollama: una petición mínima con `keep_alive` largo para que el modelo quede en memoria.
- Piper: sintetizar una palabra.

Esto cumple “Modelos listos antes del primer turno”. Aumenta el tiempo de `POST /session` (unos segundos); la interfaz muestra “conectando” mientras tanto.

### 8. Qwen3 sin modo _thinking_

Qwen3 razona por defecto y eso arruina el tiempo al primer token. Se desactiva por la opción de Ollama (`think: false`) si la versión de Pipecat/Ollama la deja pasar; si no, con `/no_think` en el _prompt_ de sistema y filtrando cualquier bloque `<think>` antes del TTS.

### 9. Métricas con un _observer_ propio

Un observador (`metrics.py`) mira los _frames_ que pasan por el pipeline y anota marcas de tiempo por turno:

| Marca                | Evento (frame candidato a verificar)                                                |
| -------------------- | ----------------------------------------------------------------------------------- |
| `t0` fin de voz      | VAD detecta que el usuario dejó de hablar (`VADUserStoppedSpeakingFrame` o similar) |
| fin de turno         | Smart Turn confirma el turno (`UserStoppedSpeakingFrame`)                           |
| STT listo            | `TranscriptionFrame` final                                                          |
| primer token         | primer `LLMTextFrame` tras el turno                                                 |
| primer audio TTS     | primer `TTSAudioRawFrame`                                                           |
| primer audio enviado | primer audio que llega a `transport.output()` / `BotStartedSpeakingFrame`           |

Las medidas no son marcas consecutivas, porque el STT de Whisper (segmentado) y el detector de fin de turno corren en paralelo tras la VAD:

- `turn_detection_ms` = fin de turno − t0
- `stt_ms` = transcripción final − t0
- `llm_ttft_ms` = primer token del LLM − lo último entre fin de turno y transcripción
- `tts_ttfb_ms` = primer audio del TTS − primer token del LLM
- `total_ms` = primer audio enviado − t0

t0 es la marca de la VAD menos su `stop_secs`. Si la VAD detecta voz antes del fin de turno, es el mismo turno (pausa a mitad de frase); si la detecta después del fin de turno pero antes del primer audio, el turno queda `complete: false` sin `total_ms`. Se prefieren marcas propias sobre las métricas TTFB internas de Pipecat porque estas miden desde que cada servicio recibe su entrada, no desde el fin de voz, y su semántica cambia entre versiones; aun así se registran en el log para comparar.

Al tener el primer audio se envía al cliente un mensaje RTVI de servidor (`server-message`) con:

```json
{
  "type": "turn-metrics",
  "turn": 3,
  "complete": true,
  "language": "es",
  "models": { "stt": "whisper-small", "llm": "qwen3-1.7b", "tts": "piper-es" },
  "turn_detection_ms": 210,
  "stt_ms": 180,
  "llm_ttft_ms": 240,
  "tts_ttfb_ms": 90,
  "total_ms": 720
}
```

Un turno interrumpido se emite con `complete: false` y medidas `null`. Cada registro también se escribe en el log como una línea JSON.

La lógica de cálculo vive en una clase pura (recibe eventos con marcas de tiempo, devuelve registros) para poder probarla sin audio.

### 10. Interfaz: Vite + TypeScript + cliente JS de Pipecat

- Vite + TypeScript sin _framework_ de componentes: la página es pequeña y así es fácil de leer.
- Para WebRTC y RTVI se usa el cliente oficial (`@pipecat-ai/client-js` + `@pipecat-ai/small-webrtc-transport`), que resuelve señalización, ICE, transcripciones y mensajes del servidor. Se verifica en la versión instalada que permita enviar el idioma y la combinación de modelos junto a la oferta al endpoint `POST /session`; si no lo permite, se usa `RTCPeerConnection` nativo y un _data channel_ para los mensajes.
- El transporte se crea con `WavMediaManager` (micrófono con `getUserMedia`; el audio del agente lo reproduce un `<audio>` de la página). Sin ese parámetro usa `DailyMediaManager`, que al conectar descarga código de los servidores de Daily (`c.dailywebrtc.net`): sin internet la sesión no arranca, y en el navegador integrado de Claude se quedaba en «Conectando…».
- Durante el desarrollo, el _proxy_ de Vite reenvía `/models` y `/session` al backend (`localhost:8000`), evitando CORS. Igual se habilita CORS para `localhost:5173` en FastAPI.

Alternativa: React. Se descarta por ahora; si la interfaz crece se puede migrar.

### 11. Licencias

| Componente               | Licencia                                                                        | Uso comercial                               |
| ------------------------ | ------------------------------------------------------------------------------- | ------------------------------------------- |
| Pipecat                  | BSD-2-Clause                                                                    | Sí                                          |
| FastAPI                  | MIT                                                                             | Sí                                          |
| Silero VAD               | MIT                                                                             | Sí                                          |
| Smart Turn v3            | Abierta (verificar en el repo de pipecat-ai/smart-turn)                         | Verificar                                   |
| faster-whisper / Whisper | MIT                                                                             | Sí                                          |
| Qwen3                    | Apache-2.0                                                                      | Sí                                          |
| Ollama                   | MIT                                                                             | Sí                                          |
| Piper (motor)            | El proyecto activo `piper1-gpl` es GPL-3.0; el original `rhasspy/piper` era MIT | **Revisar**: GPL condiciona la distribución |
| Voces de Piper           | Varía por voz (algunas CC BY, otras sin uso comercial)                          | **Revisar por voz**                         |

El registro expone la licencia de cada opción (`model-catalog`) para que la interfaz la muestre.

### 12. `start-dev.sh`: un comando para el entorno de desarrollo

Script de Bash en la raíz del repositorio. Al ejecutarse:

1. **Comprueba requisitos** y, si falta algo, termina con un mensaje que dice qué falta y cómo instalarlo: `uv`, `node`/`npm`, `ollama`, y las voces de Piper en `backend/models/piper/`.
2. **Instala dependencias si faltan**: `uv sync` en `backend/` y `npm install` en `frontend/` cuando no existe `node_modules/`.
3. **Ollama**: si no responde en `localhost:11434`, lo arranca con `ollama serve` en segundo plano. Al salir solo lo detiene si lo arrancó el propio script.
4. **Levanta en paralelo**:
   - API: `uv run uvicorn app.main:app --reload --port 8000` en `backend/`.
   - Interfaz: `npm run dev` en `frontend/` (Vite, puerto 5173).

   La salida de cada proceso lleva un prefijo (`[api]`, `[web]`) para distinguirla.
5. **Avisa** cuando la API responde en `GET /models` y muestra la URL de la interfaz.
6. **Cierre limpio**: un `trap` sobre `INT`/`TERM`/`EXIT` detiene los procesos que lanzó, así `Ctrl+C` no deja puertos ocupados.

Los puertos se pueden cambiar con las variables `API_PORT` y `WEB_PORT` (8000 y 5173 por defecto); el *proxy* de Vite lee `API_PORT`. `OLLAMA_HOST` (por defecto `127.0.0.1:11434`) dice dónde buscar Ollama y dónde arrancarlo; la API lo recibe como `OLLAMA_URL`. Antes de anunciar que todo está listo, el script comprueba que la interfaz siga viva (Vite 8 se niega a abrir un segundo servidor del mismo proyecto).

Alternativas consideradas: `honcho`/`foreman` con un `Procfile`, o `concurrently` desde npm. Se descartan porque añaden otra dependencia y esconden lo que pasa; un script de Bash corto se lee de un vistazo. `docker compose` no conviene aquí: Ollama y los modelos en CPU van mejor fuera de contenedores en macOS.

No se escribe una spec para el script: es herramienta de desarrollo, no comportamiento del agente. Sus criterios de aceptación están en `tasks.md`.

## Risks / Trade-offs

- [Latencia en CPU por encima de 800 ms, sobre todo Whisper `turbo` y Qwen3 4B] → El banco de pruebas existe para medirlo; las opciones por defecto son las más pequeñas.
- [Memoria: Whisper + Qwen3 4B + Piper + Smart Turn en 16 GB] → Una sola sesión activa; cerrar la anterior libera los servicios; Ollama gestiona su propia memoria.
- [Nombres de Pipecat distintos a los del diseño] → Tarea explícita de verificación antes de escribir el pipeline; los nombres reales se anotan en el README del backend.
- [La espera de Smart Turn y del VAD (`stop_secs`) suma latencia fija] → Se mide por separado (`turn_detection_ms`) para ver su peso; ajustar parámetros queda para cambios posteriores.
- [Qwen3 deja escapar razonamiento al TTS] → Desactivar _thinking_ y filtrar `<think>` (decisión 8).
- [Calentar modelos hace lento `POST /session`] → Es aceptable en un banco de pruebas; la interfaz muestra el estado “conectando”.
- [Whisper `small` y Qwen3 1.7B rinden peor en un idioma que en otro] → Las métricas y la transcripción llevan el idioma, así se comparan por separado; si un idioma queda corto se cambia su valor por defecto en el registro.
- [`start-dev.sh` deja procesos huérfanos si se mata con `kill -9`] → El script avisa al arrancar si los puertos ya están ocupados y dice qué proceso los usa.
- [Licencia GPL de Piper] → Aceptable para pruebas locales; antes de producción decidir entre `piper1-gpl`, el Piper MIT original o otro TTS.

## Migration Plan

No aplica: proyecto nuevo, sin datos ni usuarios previos.

## Open Questions

- Qué voz de Piper en español suena mejor (México o España) y cuál en inglés: se decide escuchándolas y revisando su licencia; solo cambia la entrada del registro.
- Valores finales de `stop_secs` del VAD y umbral de Smart Turn: se ajustan con las métricas, sin cambiar specs.
