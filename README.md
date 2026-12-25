# stt-llm-tts-fast

Banco de pruebas local de un agente de voz en cascada: VAD → fin de turno → STT → LLM pequeño → TTS, todo en tu equipo. Sirve para comparar combinaciones de modelos y medir la latencia de cada turno, en español o en inglés.

| Parte | Qué es | Guía |
|---|---|---|
| `backend/` | FastAPI + Pipecat: catálogo de modelos, sesión de voz por WebRTC y métricas | [backend/README.md](backend/README.md) |
| `frontend/` | Consola web (Vite + TypeScript): selectores, conversación, banda animada con la voz del agente y latencia, en modo claro y oscuro | [frontend/README.md](frontend/README.md) |
| `openspec/` | Especificaciones y cambios (OpenSpec) | `openspec list` |

## Arranque rápido

Requisitos (macOS):

- [uv](https://docs.astral.sh/uv/), Node.js 20+ con npm y [Ollama](https://ollama.com).
- Modelos de Ollama: `qwen3:4b-instruct` (por defecto; el único que admite tareas en segundo plano) y, si quieres comparar, `qwen3:1.7b`.
- Las voces de Piper `es_MX-claude-high` y `en_US-amy-medium` en `backend/models/piper/` (si faltan, el script dice cómo descargarlas).
- Los modelos de voz descargados una vez: `cd backend && uv run python -m scripts.download_models` (todos, ~14 GB; con `--only` se eligen). Qwen3-ASR, Parakeet, Cohere Transcribe y Orukeet necesitan un Mac con Apple Silicon. Ribbon 1 corre en CPU, pero su licencia es AGPL-3.0: revísala antes de ofrecer un servicio con él. Detalles y licencias en el [README del backend](backend/README.md).

Con todo eso:

```bash
./start-dev.sh
```

El script:

1. Comprueba los requisitos y termina con un mensaje claro si falta algo.
2. Instala dependencias si faltan (`uv sync`, `npm install`).
3. Arranca Ollama si no responde, y al salir lo detiene solo si lo arrancó él. Lo arranca con `OLLAMA_NUM_PARALLEL=2`.
4. Levanta la API (`uvicorn --reload`) y la interfaz (`npm run dev`) con la salida marcada como `[api]` y `[web]`.
5. Espera a que la API responda y muestra la URL de la interfaz: <http://localhost:5173>.

**Ctrl+C** detiene todo lo que lanzó; no quedan puertos ocupados.

### Si abres Ollama por tu cuenta

Las tareas en segundo plano necesitan que Ollama atienda dos peticiones a la vez: una para la conversación y otra para los subagentes. Sin eso funciona, pero la voz se retrasa mientras hay tareas. El script lo configura cuando arranca Ollama él mismo; si usas la aplicación, ejecuta esto y vuelve a abrirla (hay que repetirlo después de reiniciar el Mac):

```bash
launchctl setenv OLLAMA_NUM_PARALLEL 2
```

### Puertos

| Variable | Por defecto |
|---|---|
| `API_PORT` | `8000` |
| `WEB_PORT` | `5173` |
| `OLLAMA_HOST` | `127.0.0.1:11434` (dirección de Ollama; si no responde, el script lo arranca ahí) |

```bash
API_PORT=8010 WEB_PORT=5180 ./start-dev.sh
```

Si un puerto está ocupado, el script lo avisa y no arranca nada.

## Tareas en segundo plano

Pide, por ejemplo, «Analiza el ausentismo por departamento y hazme un gráfico». El agente avisa, crea un subagente y sigue conversando; cuando termina y hay una pausa, cuenta el resultado y muestra el gráfico. Los datos de Recursos Humanos son ficticios. Cómo funciona: [README del backend](backend/README.md#tareas-en-segundo-plano).

## Licencias

El motor Piper (`piper-tts`) es **GPL-3.0** y corre dentro del proceso del backend: bien para pruebas locales, a revisar antes de distribuir. Detalles por modelo en el catálogo (`GET /models`) y en el README del backend.
