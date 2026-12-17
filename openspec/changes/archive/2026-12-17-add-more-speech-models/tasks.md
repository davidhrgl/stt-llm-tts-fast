# Tasks

## 1. Dependencias y verificación de paquetes

- [x] 1.1 Agregar el extra `kokoro` de Pipecat y los paquetes `parakeet-mlx` y `supertonic` (los MLX con marcador `sys_platform == 'darwin' and platform_machine == 'arm64'`); verificar con `uv sync` y con un script que importa los tres paquetes sin errores
- [x] 1.2 Elegir el puerto MLX de Qwen3-ASR (`mlx-qwen3-asr` o `qwen3-asr-mlx`) según la decisión 2 de `design.md` y agregarlo; verificar transcribiendo un `.wav` de prueba en español y otro en inglés con el modelo 0.6B cargado desde una ruta local, y anotar en `design.md` el paquete y la versión elegidos
- [x] 1.3 Comprobar las licencias de los paquetes elegidos (archivo LICENSE de cada uno) y la licencia de Parakeet v3 en su ficha oficial; verificar anotándolas en la tabla de licencias de `backend/README.md`

## 2. Descarga de modelos

- [x] 2.1 Ampliar `scripts/download_models.py` con Qwen3-ASR 0.6B y 1.7B, Parakeet v3, Kokoro (`kokoro-v1.0.onnx` y `voices-v1.0.bin` en `models/kokoro/`) y Supertonic 3 (en `models/supertonic/`), con opción `--only <modelo>`; verificar ejecutándolo y comprobando que los archivos quedan en disco
- [x] 2.2 Verificar que cada modelo se carga sin red: con `HF_HUB_OFFLINE=1`, un script carga los cinco modelos desde disco sin errores

## 3. Catálogo (`model-catalog`)

- [x] 3.1 Añadir a `ModelOption` el `warm_up(service, language)` opcional y mover ahí el calentamiento de Whisper, Piper y Ollama; `pipeline.warm_up()` llama al de cada opción elegida; verificar con las pruebas existentes y con una sesión e2e por defecto que el log muestra «Calentamiento terminado»
- [x] 3.2 Implementar las comprobaciones de disponibilidad nuevas (pesos en disco, Apple Silicon, paquete importable) con motivos legibles; verificar con pruebas unitarias que simulan pesos ausentes, otra plataforma y paquete ausente
- [x] 3.3 Registrar las cinco opciones nuevas (`qwen3-asr-0.6b`, `qwen3-asr-1.7b`, `parakeet-v3`, `kokoro`, `supertonic`) con nombre, licencia con sus condiciones, idiomas `es`/`en` y sin `default_for`; verificar con una prueba de `GET /models` que aparecen con esos campos y que los valores por defecto no cambian

## 4. Servicios de STT (MLX)

- [x] 4.1 Crear `app/stt_mlx.py` con la clase base por segmento (WAV → `float32` 16 kHz, inferencia en hilo, `TranscriptionFrame` con el idioma de la sesión); verificar con una prueba unitaria que usa un modelo falso
- [x] 4.2 Implementar el servicio de Qwen3-ASR (ambos tamaños, idioma como pista) y su `warm_up`; verificar con una sesión e2e en español y otra en inglés con `qwen3-asr-0.6b` y otra con `qwen3-asr-1.7b`
- [x] 4.3 Implementar el servicio de Parakeet y su `warm_up`; verificar con una sesión e2e en español y otra en inglés con `parakeet-v3`

## 5. Servicios de TTS

- [x] 5.1 Conectar Kokoro con `KokoroTTSService` desde `models/kokoro/`, voz según el idioma, y su `warm_up`; verificar con una sesión e2e en español y otra en inglés que el agente responde con la voz del idioma
- [x] 5.2 Crear `app/tts_supertonic.py` (síntesis en hilo, audio en trozos, sin descarga automática), voz según el idioma, y su `warm_up`; verificar con una sesión e2e en español y otra en inglés
- [x] 5.3 Comprobar las interrupciones con Kokoro y Supertonic; verificar con el cliente e2e (frase con `!`) que el agente se calla y el turno queda incompleto

## 6. Integración y mediciones

- [x] 6.1 Medir cada opción nueva con el cliente e2e (5 turnos, es y en), combinada con Qwen3 1.7B y con la otra categoría por defecto; verificar que las medianas quedan en la tabla de `backend/README.md`
- [x] 6.2 Probar en Chrome al menos una sesión con un STT nuevo y otra con un TTS nuevo; verificar que la tabla de latencia de la interfaz muestra los turnos y la combinación en «En uso»
- [x] 6.3 Comprobar el uso de memoria con `qwen3-asr-1.7b` + `qwen3-4b`; verificar anotando el pico (Monitor de Actividad o `ps`) en `backend/README.md`
- [x] 6.4 Actualizar `backend/README.md` y el README raíz (modelos, requisitos de Apple Silicon, descarga, licencias con condiciones); verificar que cada opción nueva aparece con su licencia y requisito
- [x] 6.5 Ejecutar `openspec validate add-more-speech-models --strict`, las pruebas del backend y `npm test`/typecheck del frontend; verificar que todo pasa

## Workflow follow-up

- Archivar el cambio con `/openspec-archive-change` cuando las tareas estén completas.
- Un cambio posterior puede elegir nuevos valores por defecto con las mediciones de 6.1.
