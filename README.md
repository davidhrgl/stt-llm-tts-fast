# ollinmind · Banco de voz

Un agente de voz que corre completo en tu equipo. Le hablas, te contesta con voz y puede hacer tareas mientras sigues conversando. Sirve para probar combinaciones de modelos abiertos y medir cuánto tarda cada parte, en español o en inglés.

Está construido con **[Pipecat](https://github.com/pipecat-ai/pipecat)**, el framework abierto de agentes de voz en Python: [qué componentes usa](#construido-con-pipecat).

[![Vista previa: conversación con el agente y resultado de una tarea en segundo plano](docs/media/demo.gif)](docs/media/demo.mp4)

**[Ver el video completo con audio](docs/media/demo.mp4)** (90 segundos). Las voces son sintéticas y los datos, ficticios.

## Qué puede hacer

| Función | Detalle |
|---|---|
| **Conversar por voz** | Detecta cuándo terminas de hablar, y puedes interrumpir al agente |
| **Elegir los modelos** | 8 de voz a texto (STT), 2 de lenguaje (LLM) y 4 de texto a voz (TTS), sin tocar código |
| **Leer la conversación como dictado** | Con los STT rápidos, el texto aparece mientras hablas |
| **Delegar tareas** | Un subagente consulta datos y hace gráficos en segundo plano; el agente cuenta el resultado cuando hay una pausa |
| **Medir la latencia** | Cada turno muestra lo que tardó cada etapa frente a su objetivo |
| **Clonar voces** | Con uno o varios audios, hasta 50 segundos en total |
| **Generar audio** | Escribe un texto y descárgalo en WAV, con tu voz clonada o con las del catálogo |

La interfaz tiene modo claro y oscuro, y se adapta a pantallas pequeñas y grandes.

El audio y el texto no salen de tu equipo. Solo hace falta internet para instalar y descargar los modelos, aunque la conversación necesita que el equipo esté conectado a una red (ver [problemas conocidos](backend/README.md#problemas-conocidos)).

## Capturas

| Conversación con una tarea en curso | Resultado con gráfico |
|---|---|
| ![El agente responde mientras hay una tarea en curso](docs/media/conversacion.png) | ![El agente cuenta el resultado y muestra un gráfico de barras](docs/media/tareas.png) |

| Latencia por turno | Clonación y generación de audio |
|---|---|
| ![Gráficas y tabla con la latencia de cada etapa](docs/media/latencia.png) | ![Formulario para clonar una voz y generar audio con ella](docs/media/clonacion.png) |

<details>
<summary>Modo claro</summary>

![La consola en modo claro](docs/media/modo-claro.png)

</details>

## Instalación

Está probado en un MacBook Pro M1 Pro con 16 GB de memoria. Los scripts son para macOS.

### 1. Instala las herramientas

[uv](https://docs.astral.sh/uv/), Node.js 20 o superior y [Ollama](https://ollama.com). Con Homebrew:

```bash
brew install uv node ollama
```

### 2. Prepara el proyecto y elige los modelos

```bash
git clone https://github.com/davidhrgl/stt-llm-tts-fast.git && cd stt-llm-tts-fast
```

```bash
./setup.sh
```

El script instala las dependencias (unos 2 GB) y muestra la lista de modelos, con su tamaño, su licencia y cuáles ya tienes. Tú decides:

- **Enter:** solo los esenciales que falten.
- **Números o nombres:** los que quieras, por ejemplo `1 5 9 11`.
- **`todo`:** todos los que admite tu equipo.
- **`salir`:** ninguno.

Antes de descargar te dice cuánto ocupan y te pide confirmación. Puedes repetirlo cuando quieras para añadir modelos.

### 3. Arranca

```bash
./start-dev.sh
```

Abre <http://localhost:5173>. **Ctrl+C** detiene todo lo que lanzó el script.

## Qué modelos necesito

| Quiero… | Modelos | Descarga |
|---|---|---|
| **Empezar** (esenciales) | `whisper-small` `qwen3-4b` `piper-es` `piper-en` | 3,2 GB |
| **Respuestas más rápidas** (Apple Silicon) | los esenciales y `cohere-nano` o `parakeet-v3` | 4,1 o 5,5 GB |
| **Clonar mi voz** (Apple Silicon) | los esenciales y `qwen3-tts` | 5,1 GB |
| **Comparar todo** | todos | unos 20 GB |

<details>
<summary>Lista completa</summary>

| Nombre | Tipo | Tamaño | Apple Silicon | Licencia |
|---|---|---|---|---|
| `whisper-small` · esencial | STT | 0,5 GB | No | MIT |
| `whisper-turbo` | STT | 1,5 GB | No | MIT |
| `qwen3-asr-0.6b` | STT | 1,8 GB | Sí | Apache-2.0 |
| `qwen3-asr-1.7b` | STT | 4,4 GB | Sí | Apache-2.0 |
| `parakeet-v3` | STT | 2,3 GB | Sí | CC-BY-4.0 |
| `cohere-nano` | STT | 0,9 GB | Sí | Apache-2.0 |
| `orukeet` | STT | 1,2 GB | Sí | CC-BY-SA-4.0 |
| `ribbon-1` | STT | 0,6 GB | No | **AGPL-3.0** |
| `qwen3-4b` · esencial | LLM | 2,5 GB | No | Apache-2.0 |
| `qwen3-1.7b` | LLM | 1,4 GB | No | Apache-2.0 |
| `piper-es` · esencial | TTS | 0,1 GB | No | Voz Apache-2.0, motor **GPL-3.0** |
| `piper-en` · esencial | TTS | 0,1 GB | No | Voz por revisar, motor **GPL-3.0** |
| `kokoro` | TTS | 0,3 GB | No | Apache-2.0, fonemizador **GPL-3.0** |
| `supertonic` | TTS | 0,4 GB | No | OpenRAIL-M, con restricciones de uso |
| `qwen3-tts` | Clonación | 1,9 GB | Sí | Apache-2.0 |

</details>

Para descargar sin preguntas, o ver qué falta:

```bash
./setup.sh --only kokoro parakeet-v3
```

```bash
./setup.sh --list
```

Un modelo sin descargar aparece en la interfaz como no disponible, con el comando para conseguirlo.

## Cómo se usa

### Conversar

1. En **Voz**, elige idioma, STT, LLM y TTS.
2. Pulsa **Iniciar conversación** y permite el micrófono. La primera vez tarda más, mientras cargan los modelos.
3. Habla cuando el estado diga **Lista**. Para cambiar de modelos, pulsa **Terminar** y empieza otra sesión.

### Pedir una tarea

Necesita el modelo `qwen3-4b`. Prueba con:

- «Analiza el ausentismo por departamento y hazme un gráfico.»
- «¿Cuántos días de vacaciones le quedan a Laura Méndez?»

El agente dice «Voy a revisarlo y te aviso» y puedes seguir hablando. Los datos de Recursos Humanos son inventados; para conectar los tuyos, cambia las consultas de [`backend/app/hr.py`](backend/app/hr.py).

### Clonar una voz y generar audio

1. En **Clonación**, graba uno de los textos propuestos o sube audios de 5 a 30 segundos.
2. Elige cuáles usar, ponle nombre y confirma que tienes permiso.
3. En **Generar audio**, escribe el texto y descarga el WAV. Con **Usar en conversación**, el agente habla con esa voz.

Clona solo tu voz o la de alguien que te haya dado permiso. Las voces se guardan en `backend/voices/`, fuera de git. En una conversación, úsalas con `whisper-small`: con Parakeet se perdieron turnos ([mediciones](backend/README.md#voz-clonada-cambio-add-voice-cloning-cliente-e2e-2026-12-25)).

## Cómo funciona

```mermaid
flowchart LR
    M([Micrófono]) -->|WebRTC| V[Detección de voz<br/>y fin de turno]
    V --> S[Voz a texto]
    S --> L[Modelo de lenguaje]
    L --> T[Texto a voz]
    T -->|WebRTC| A([Altavoz])
    L -.->|tarea| B[Subagente]
    B -.->|resultado y gráfico| T
```

| Carpeta | Qué contiene | Guía |
|---|---|---|
| `backend/` | API en FastAPI y conversación con Pipecat: modelos, tareas, voces y métricas | [backend/README.md](backend/README.md) |
| `frontend/` | Consola web en TypeScript con Vite | [frontend/README.md](frontend/README.md) |
| `openspec/` | Especificaciones y la historia de cada cambio | [openspec/specs](openspec/specs) |

### Construido con Pipecat

[Pipecat](https://docs.pipecat.ai) 1.18 conecta cada etapa y mueve el audio y el texto entre ellas. El recorrido se arma en [`backend/app/pipeline.py`](backend/app/pipeline.py).

**Componentes de Pipecat**

| Para qué | Componentes |
|---|---|
| Audio en tiempo real con el navegador | `SmallWebRTCTransport`, `SmallWebRTCConnection` y `SmallWebRTCRequestHandler` |
| Detectar la voz | `SileroVADAnalyzer` y `VADUserTurnStartStrategy` |
| Saber cuándo terminaste de hablar | `LocalSmartTurnAnalyzerV3` y `TurnAnalyzerUserTurnStopStrategy` |
| Voz a texto | `WhisperSTTService` |
| Modelo de lenguaje | `OLLamaLLMService` |
| Texto a voz | `PiperTTSService` y `KokoroTTSService` |
| Memoria de la conversación | `LLMContext` y `LLMContextAggregatorPair` |
| Ejecutar cada sesión | `Pipeline`, `PipelineWorker` y `WorkerRunner` |
| Tareas en segundo plano | `BaseWorker`, `job`, `FunctionSchema` y `ToolsSchema` |
| Interfaz web | `@pipecat-ai/client-js` y `@pipecat-ai/small-webrtc-transport`, con mensajes RTVI |

**Piezas propias, hechas sobre las clases base de Pipecat**

| Pieza | Clase base | Qué añade |
|---|---|---|
| `Qwen3ASRSTTService`, `ParakeetSTTService`, `CohereSTTService` y `RibbonSTTService` | `SegmentedSTTService` | STT locales que muestran el texto mientras hablas. Orukeet usa el de Parakeet |
| `ClonedVoiceTTSService` y `SupertonicTTSService` | `TTSService` | Voces clonadas con Qwen3-TTS y voces de Supertonic |
| `EchoFilter` y `EchoReference` | `BaseAudioFilter` y `FrameProcessor` | Evitan que el agente se responda a sí mismo |
| `ThinkFilter` | `FrameProcessor` | Quita el razonamiento del modelo antes de leerlo en voz alta |
| `FirstClauseTextAggregator` | `SimpleTextAggregator` | Empieza a hablar en la primera coma, para responder antes |
| `TaskWorker` | `BaseWorker` | El subagente de cada tarea |
| `TurnMetricsObserver` | `BaseObserver` | Mide la latencia de cada etapa |

### Latencia

La meta es responder en menos de 800 ms desde que dejas de hablar. En las pruebas con voz sintética, la mediana fue de 1361 ms con los modelos esenciales y de 781 ms con `cohere-nano`. Todas las medidas están en el [README del backend](backend/README.md#mediciones).

## Problemas frecuentes

| Qué pasa | Qué hacer |
|---|---|
| Un modelo sale como no disponible | Descárgalo con `./setup.sh`; el motivo aparece en la interfaz |
| «El puerto ya está en uso» | `API_PORT=8010 WEB_PORT=5180 ./start-dev.sh` |
| La voz se retrasa mientras hay una tarea | Ollama atiende una petición a la vez. Ejecuta `launchctl setenv OLLAMA_NUM_PARALLEL 2` y vuelve a abrirlo; hay que repetirlo al reiniciar el Mac. Si lo arranca `start-dev.sh`, ya queda configurado |
| Va lento o se corta | Cierra otras aplicaciones y elige modelos más ligeros: 16 GB van justos con los grandes |
| Ollama está en otra dirección | `OLLAMA_HOST=127.0.0.1:11500 ./start-dev.sh` |

## Pruebas

```bash
cd backend && uv run pytest
```

```bash
cd frontend && npm test
```

## Licencia

El código de este repositorio se publica con la [licencia Apache 2.0](LICENSE). Copyright 2026 davidhrgl.

Los modelos y las dependencias no se incluyen: se descargan aparte y cada uno conserva su licencia. Algunas ponen condiciones:

- **Piper** (GPL-3.0) y el fonemizador de **Kokoro** (GPL-3.0) corren dentro del backend: revísalo antes de distribuir la aplicación.
- **Ribbon 1** (AGPL-3.0) puede obligar a publicar el código si ofreces un servicio con él.
- **Parakeet** y **Orukeet** piden atribución, y **Supertonic** limita algunos usos.

El detalle está en el [README del backend](backend/README.md#licencias-a-tener-en-cuenta).
