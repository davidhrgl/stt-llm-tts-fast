# Tasks

## 1. Preparación del entorno

- [x] 1.1 Crear `backend/` con `uv init` (Python 3.12) y agregar `pipecat-ai` con los extras de WebRTC, Silero, Smart Turn local, Whisper, Ollama y Piper, más `fastapi` y `uvicorn`; verificar con `uv run python -c "import pipecat; print(pipecat.__version__)"`
- [x] 1.2 Instalar Ollama, descargar `qwen3:1.7b` y `qwen3:4b-instruct` (ver nota del registro en `design.md`); verificar con `ollama list` y con una petición a `http://localhost:11434/api/tags`
- [x] 1.3 Descargar una voz de Piper en español y otra en inglés (archivos `.onnx` y `.onnx.json`) a `backend/models/piper/`, anotando la licencia de cada voz; verificar sintetizando una frase de prueba en cada idioma a un `.wav` y escuchándolas
- [x] 1.4 Agregar `backend/models/` y los entornos virtuales a `.gitignore`; verificar con `git status` que no aparecen archivos de modelos

## 2. Verificación de la API de Pipecat

- [x] 2.1 Revisar en la versión instalada (código en `.venv` y ejemplos oficiales de SmallWebRTC) los nombres reales del transporte WebRTC, Silero VAD, Smart Turn v3, Whisper, Ollama, Piper, agregadores de contexto, RTVI y los *frames* de la tabla de métricas de `design.md`; verificar importándolos todos en un script `backend/scripts/check_imports.py` que termina sin errores
- [x] 2.2 Anotar en `backend/README.md` la versión de Pipecat y los nombres confirmados (y cualquier diferencia con `design.md`); verificar que el README lista cada componente de la decisión 4

## 3. Registro de modelos (`model-catalog`)

- [x] 3.1 Implementar `app/registry.py` con los idiomas (`es` por defecto, `en`) y las opciones iniciales (`whisper-small`, `whisper-turbo`, `qwen3-1.7b`, `qwen3-4b`, `piper-es`, `piper-en`), sus licencias, idiomas admitidos, valores por defecto por idioma y `check()`; verificar con pruebas unitarias que para cada idioma cada categoría tiene exactamente una opción por defecto y que esa opción admite el idioma
- [x] 3.2 Añadir pruebas de `check()` simulando Ollama caído y archivo de voz ausente; verificar que devuelven `available: false` con un motivo legible
- [x] 3.3 Implementar `GET /models` en `app/main.py`; verificar con una prueba de FastAPI (`TestClient`) que la respuesta tiene `languages`, `stt`, `llm` y `tts`, con `id`, `name`, `license`, `languages`, `available` y los valores por defecto por idioma
- [x] 3.4 Implementar la validación de combinación (idioma o id desconocido, opción no disponible u opción que no admite el idioma → 4xx con la categoría y el motivo); verificar con pruebas unitarias de los cuatro casos

## 4. Métricas por turno (`latency-metrics`, lógica pura)

- [x] 4.1 Implementar en `app/metrics.py` el calculador de turnos que recibe eventos con marca de tiempo y produce registros con `language`, `turn_detection_ms`, `stt_ms`, `llm_ttft_ms`, `tts_ttfb_ms`, `total_ms` y `complete`; verificar con pruebas unitarias de un turno completo y de que `total_ms` es mayor o igual que cada componente
- [x] 4.2 Cubrir el turno interrumpido antes del primer audio (`complete: false`, medidas vacías); verificar con una prueba unitaria

## 5. Pipeline y sesión (`voice-session`)

- [x] 5.1 Implementar `app/pipeline.py`: dados un idioma y una combinación, crear los servicios del registro y armar el pipeline (VAD, Smart Turn, STT con el código de idioma de la sesión, LLM con el *prompt* de sistema de ese idioma y respuestas cortas, TTS con la voz de ese idioma, interrupciones activadas); verificar con un script que arma el pipeline en español y en inglés sin conexión y no lanza errores
- [x] 5.2 Desactivar el modo *thinking* de Qwen3 (opción de Ollama o `/no_think`) y filtrar bloques `<think>`; verificar con una llamada directa al servicio que la respuesta no contiene `<think>` y que el primer token llega en menos de 1 s con el modelo ya cargado
- [x] 5.3 Implementar el calentamiento de Whisper, Ollama y Piper antes de declarar la sesión lista; verificar en el log que el calentamiento termina antes de responder `POST /session`
- [x] 5.4 Implementar `app/session.py` (una sesión activa, reemplazo y cierre con liberación de recursos) y `POST /session` con la oferta SDP, el idioma y la combinación; verificar con pruebas que una segunda sesión cierra la primera, que sin idioma se usa español y que la selección parcial usa los valores por defecto del idioma de la sesión
- [x] 5.5 Detectar desconexión del cliente y cerrar la sesión; verificar en el log que al cerrar la pestaña la sesión se libera
- [x] 5.6 Conectar el observador de métricas al pipeline, enviar `turn-metrics` por RTVI y escribir cada turno como línea JSON en el log; verificar en una conversación real que el log muestra una línea por turno
- [x] 5.7 Documentar en `backend/README.md` cómo arrancar el backend (`uv run uvicorn app.main:app`) y sus requisitos (Ollama en marcha, voces en español e inglés descargadas); verificar siguiendo el README desde una terminal nueva

## 6. Interfaz web (`web-console`)

- [x] 6.1 Crear `frontend/` con Vite + TypeScript, *proxy* de `/models` y `/session` hacia `localhost:${API_PORT:-8000}`, y agregar el cliente JS de Pipecat con su transporte SmallWebRTC; verificar con `npm run dev` que la página carga
- [x] 6.2 Confirmar en la versión instalada del cliente JS cómo enviar el idioma y la combinación de modelos junto con la oferta a `POST /session` (o pasar a `RTCPeerConnection` nativo según `design.md`); verificar con una sesión de prueba que el backend recibe el idioma y los tres ids
- [x] 6.3 Mostrar el selector de idioma y los selectores de STT, LLM y TTS desde `GET /models`, con valores por defecto, opciones no disponibles deshabilitadas con su motivo, licencia visible y error si el backend no responde; verificar apagando Ollama y el backend
- [x] 6.4 Al cambiar el idioma, deshabilitar las opciones que no lo admiten y preseleccionar los valores por defecto de ese idioma; verificar con una prueba unitaria de la función de filtrado y eligiendo inglés en el navegador (`piper-es` queda deshabilitado)
- [x] 6.5 Implementar iniciar/terminar sesión, estados (desconectada, conectando, lista, error), error de micrófono denegado y selectores de idioma y modelos bloqueados durante la sesión mostrando el idioma y la combinación activos; verificar cada estado a mano en el navegador
- [x] 6.6 Mostrar la transcripción del usuario y el texto del agente a medida que llegan; verificar con una conversación de tres turnos
- [x] 6.7 Mostrar la tabla de latencia por turno (marcando dentro/fuera de 800 ms e incompletos) y el resumen con medianas; verificar con una prueba unitaria de la función de mediana y viendo la tabla en una conversación real
- [x] 6.8 Documentar en `frontend/README.md` cómo instalar y arrancar la interfaz; verificar siguiendo el README desde una terminal nueva

## 7. Script de desarrollo (`start-dev.sh`)

- [x] 7.1 Crear `start-dev.sh` en la raíz (ejecutable, `set -euo pipefail`) con la comprobación de requisitos de `design.md` (`uv`, `node`/`npm`, `ollama`, voces de Piper) y la instalación de dependencias si faltan; verificar quitando temporalmente una voz que el script termina con un mensaje claro de qué falta
- [x] 7.2 Arrancar Ollama si no responde (y detenerlo al salir solo si lo arrancó el script) y avisar si los puertos `API_PORT`/`WEB_PORT` están ocupados; verificar ejecutándolo con Ollama apagado y luego encendido
- [x] 7.3 Levantar en paralelo la API (`uvicorn --reload`) y la interfaz (`npm run dev`) con prefijos `[api]`/`[web]`, esperar a que `GET /models` responda y mostrar la URL de la interfaz; verificar que con un solo comando la página carga y muestra el catálogo
- [x] 7.4 Detener todo con `trap` al recibir `Ctrl+C`; verificar con `lsof -i :8000 -i :5173` que no quedan procesos escuchando tras salir
- [x] 7.5 Documentar `start-dev.sh` (requisitos, variables `API_PORT`/`WEB_PORT`, cómo detenerlo) en un `README.md` en la raíz que enlace a los README de `backend/` y `frontend/`; verificar siguiendo el README desde una terminal nueva

## 8. Integración de punta a punta

Todas las pruebas de este bloque se hacen arrancando con `./start-dev.sh`.

- [x] 8.1 Conversar en español con la combinación por defecto al menos cinco turnos, incluida una interrupción y una pausa a mitad de frase; verificar que se cumplen los escenarios de `voice-session` y anotar las medianas obtenidas en `backend/README.md`
- [x] 8.2 Conversar en inglés con la combinación por defecto para inglés al menos cinco turnos, incluida una interrupción; verificar que el agente transcribe y responde en inglés con la voz inglesa, y anotar las medianas en `backend/README.md`
- [x] 8.3 En una sesión en español, decir una frase en inglés; verificar que el agente sigue respondiendo en español
- [x] 8.4 Repetir con `whisper-turbo` y `qwen3-4b` en una sesión nueva; verificar que la tabla refleja la nueva combinación y anotar las medianas para comparar
- [ ] 8.5 Desconectar internet con los modelos descargados y repetir una conversación corta; verificar que funciona igual
  - **Resultado (2026-12-11): no pasó.** Con Wi-Fi apagado el backend y los modelos funcionan (no abren conexiones fuera de la máquina y ofrecen `127.0.0.1`), pero Chrome no manda ninguna candidata ICE, ni siquiera abierto con `--allow-loopback-in-peer-connection`. Sin una interfaz de red activa la conexión WebRTC no se completa. Queda como limitación conocida (ver `backend/README.md`).
- [x] 8.6 Correr `openspec validate add-voice-pipeline-base --strict` y todas las pruebas del backend y la interfaz; verificar que todo pasa

## Workflow follow-up

- Archivar el cambio con `/openspec-archive-change` cuando el usuario haya revisado la implementación.
