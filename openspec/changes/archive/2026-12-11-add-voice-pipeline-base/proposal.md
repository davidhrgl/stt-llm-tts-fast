# Proposal

## Why

Queremos llevar un agente de voz en español y en inglés a llamadas telefónicas, pero hoy no tenemos forma de comparar combinaciones de modelos abiertos (STT, LLM, TTS) ni de saber cuánto aporta cada uno a la latencia. Este cambio crea la base del banco de pruebas: un pipeline de voz en cascada, local y en CPU, donde los modelos se eligen desde una interfaz web y cada turno muestra su latencia por componente, con la meta de 500–800 ms hasta el primer audio.

## What Changes

- Nuevo backend en Python (FastAPI + Pipecat) que orquesta el pipeline VAD → detección de fin de turno → STT → LLM → TTS.
- Idioma de conversación elegido por sesión: español (por defecto) o inglés. Igual que los modelos, se elige al iniciar la sesión y no cambia durante ella.
- Registro de modelos en el backend: cada opción de STT, LLM y TTS declara su identificador, su nombre visible, su licencia, los idiomas que admite y cómo crear su servicio.
- API HTTP:
  - `GET /models`: lista los idiomas y las opciones disponibles por categoría.
  - `POST /session`: inicia una sesión de voz con el idioma y la combinación elegidos. La configuración solo se aplica al iniciar una sesión nueva.
- Audio en tiempo real entre navegador y backend por WebRTC, usando el transporte WebRTC local de Pipecat.
- Detección de voz con Silero VAD y de fin de turno con Smart Turn v3.
- Stack inicial en CPU: faster-whisper (Whisper small/turbo, int8) para STT, Qwen3 pequeño (1.7B–4B) vía Ollama para el LLM y Piper con una voz en español y otra en inglés para TTS.
- Medición de latencia por turno y por componente (fin de turno, STT, primer token del LLM, primer audio del TTS y total hasta el primer audio), enviada a la interfaz en tiempo real.
- Interfaz web separada del backend para elegir modelos, conversar y ver las métricas.
- Script `start-dev.sh` en la raíz que, con un solo comando, comprueba requisitos, levanta la API y la interfaz en modo desarrollo y las detiene juntas.

### Fuera de alcance

- Telefonía real (Twilio, Telnyx u otros). El diseño deja el transporte aislado para añadirla después, pero este cambio no la implementa.
- Cambiar modelos o idioma a mitad de una llamada o sesión. Para probar otra combinación u otro idioma se inicia una sesión nueva.
- Detección automática del idioma o conversaciones que mezclen español e inglés en una misma sesión.
- Idiomas distintos de español e inglés.
- Despliegue en la nube, contenedores de producción, autenticación o multiusuario. Tampoco hay scripts de arranque para producción: `start-dev.sh` es solo para desarrollo local en macOS.
- Modelos candidatos posteriores (Qwen3-ASR, Parakeet, Vosk, Kokoro, Supertonic) y aceleración por GPU/Metal.
- Guardar o exportar históricos de métricas entre sesiones.
- Interrupciones avanzadas (_barge-in_ afinado), herramientas o llamadas a funciones desde el LLM.

## Capabilities

### New Capabilities

- `model-catalog`: catálogo de idiomas y de opciones de STT, LLM y TTS que expone el backend, con su disponibilidad, licencia e idiomas admitidos, y validación de una combinación elegida.
- `voice-session`: ciclo de vida de una sesión de voz en tiempo real (inicio con un idioma y una combinación de modelos, conversación por turnos en ese idioma y cierre).
- `latency-metrics`: medición de la latencia de cada turno por componente y su entrega a la interfaz, indicando el idioma de la sesión.
- `web-console`: interfaz web para elegir el idioma y la combinación de modelos, conversar y ver las métricas de latencia.

### Modified Capabilities

Ninguna (es el primer cambio del proyecto).

## Impact

- Código nuevo: `backend/` (Python, FastAPI, Pipecat), `frontend/` (aplicación web separada) y `start-dev.sh` en la raíz. No hay código previo afectado.
- Dependencias nuevas: Pipecat y sus extras (WebRTC local, Silero, Smart Turn, Whisper, Ollama, Piper), FastAPI/Uvicorn, faster-whisper, Piper con una voz en español y otra en inglés, y Ollama instalado en la máquina con un modelo Qwen3 descargado.
- Recursos: todo corre en CPU en un M1 Pro con 16 GB; la suma de modelos cargados debe caber con margen en memoria.
- Licencias: Whisper, Qwen3, Silero VAD y Ollama permiten uso comercial; Piper y algunas voces tienen licencias a revisar (ver `design.md`).
