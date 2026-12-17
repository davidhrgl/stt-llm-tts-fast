# Proposal

## Why

Con el banco de pruebas funcionando, la latencia de la combinación por defecto ronda 1,4 s; la mayor parte se va en transcribir (whisper-small ~0,9 s en CPU) y la voz de Piper es correcta pero plana. Para encontrar una combinación más rápida y natural hace falta comparar más modelos de STT y TTS en la misma interfaz, con las mismas métricas.

## What Changes

- Nuevas opciones de STT en el catálogo, ejecutadas con MLX en la GPU del Mac (Apple Silicon):
  - **Qwen3-ASR 0.6B** y **Qwen3-ASR 1.7B** (Apache-2.0), en español e inglés.
  - **Parakeet TDT 0.6B v3** (NVIDIA, CC-BY-4.0), en español e inglés.
- Nuevas opciones de TTS, ejecutadas con ONNX en CPU:
  - **Kokoro 82M** (Apache-2.0), con una voz en español y otra en inglés, usando el servicio de Pipecat.
  - **Supertonic 3** (código MIT, pesos OpenRAIL-M), en español e inglés.
- Cada opción nueva aparece en `GET /models` y en la interfaz sin cambiar la API, con su licencia, sus idiomas y su disponibilidad. Las que necesitan Apple Silicon aparecen como no disponibles en otras máquinas, con el motivo.
- Los pesos se descargan con el script de descarga y las sesiones los cargan desde disco: nunca se descarga nada al iniciar una sesión.
- Las licencias con condiciones (atribución de CC-BY-4.0, restricciones de uso de OpenRAIL-M) se indican en el catálogo y en la documentación.
- Se miden las combinaciones nuevas con el cliente e2e y en el navegador, y se anotan las medianas junto a las actuales.

Fuera de alcance:

- Cambiar los valores por defecto: se mantienen whisper-small, Qwen3 1.7B y Piper hasta tener mediciones; elegir nuevos valores por defecto será otro cambio.
- Ejecutar los STT nuevos en CPU o en Linux (relevante para el transporte telefónico): se deja para cuando se lleve el backend a un servidor.
- Otros modelos (Vosk, Moonshine, SenseVoice…), STT en *streaming* y clonación de voz.
- Ajustar la detección de turno o el LLM.

## Capabilities

### New Capabilities

_Ninguna._

### Modified Capabilities

- `model-catalog`: el catálogo inicial deja de exigir que todo funcione en CPU (las opciones MLX dependen de la máquina); se añaden las opciones nuevas, la condición de que sus pesos estén descargados antes de usarse, la dependencia de hardware como motivo de no disponibilidad y el aviso de licencias con condiciones.

## Impact

- `backend/app/registry.py`: entradas nuevas en `OPTIONS`, con comprobaciones y fábricas.
- Código nuevo en `backend/app/`: servicios de Pipecat propios para Qwen3-ASR, Parakeet y Supertonic (Pipecat 1.18 no los trae); Kokoro usa `KokoroTTSService`.
- Dependencias nuevas: extra `kokoro` de Pipecat (kokoro-onnx), un paquete MLX para Qwen3-ASR, `parakeet-mlx` y `supertonic`. Se fijan versiones en `uv.lock`.
- `backend/scripts/download_models.py`: descarga de los pesos nuevos (~3–4 GB en total).
- Memoria: Qwen3-ASR 1.7B junto a Qwen3 4B en 16 GB puede ser justo; se documenta.
- `backend/README.md` y README raíz: modelos, licencias, requisitos y mediciones.
- La interfaz web no cambia: lee el catálogo.
