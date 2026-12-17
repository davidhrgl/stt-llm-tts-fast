# Design

## Context

- El catálogo vive en `backend/app/registry.py`: cada `ModelOption` tiene `check()` (¿está lista?) y `create(language)` (crea el servicio de Pipecat). La API y la interfaz leen el catálogo, así que no cambian.
- Pipecat 1.18 trae `KokoroTTSService` (kokoro-onnx, español e inglés). No trae Qwen3-ASR, Parakeet local ni Supertonic: su servicio NVIDIA de STT es Riva, un servidor remoto.
- `warm_up()` en `app/pipeline.py` conoce solo Whisper y Piper (usa `services.stt._model` y `services.tts._voice`). Con más motores hay que generalizarlo.
- Desde el cambio anterior, Whisper se carga desde la ruta de la caché local para no consultar Hugging Face; los modelos nuevos deben hacer lo mismo.
- Máquina: MacBook Pro M1 Pro, 16 GB. Decidido con el usuario: los STT nuevos usan MLX (GPU del Mac). Qwen3-ASR entra en sus dos tamaños.

Fuentes revisadas: repositorio oficial [QwenLM/Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR) (pesos Apache-2.0; puertos MLX de la comunidad: [mlx-qwen3-asr](https://github.com/moona3k/mlx-qwen3-asr), [qwen3-asr-mlx](https://pypi.org/project/qwen3-asr-mlx/)); [nvidia/parakeet-tdt-0.6b-v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (25 idiomas europeos, CC-BY-4.0); [Supertone/supertonic](https://huggingface.co/Supertone/supertonic/blob/main/README.md) y el paquete [supertonic](https://pypi.org/project/supertonic/) (código MIT, pesos OpenRAIL-M, `es` y `en`).

## Goals / Non-Goals

**Goals:**

- Seis opciones nuevas en el catálogo (tres STT, dos TTS; Kokoro y Supertonic sirven para ambos idiomas) que se eligen en la interfaz como las actuales.
- Mismo comportamiento que las opciones actuales: disponibilidad con motivo, carga y calentamiento antes del primer turno, métricas por turno, interrupciones.
- Funcionar sin internet una vez descargados los pesos.

**Non-Goals:**

- Cambiar los valores por defecto.
- STT en *streaming* (los tres modelos se usan por segmento, como Whisper).
- Soporte de Linux o CPU para los STT nuevos.

## Decisions

### 1. Catálogo

| id                 | Categoría | Motor                                  | Idiomas | Licencia (campo `license`)                       |
| ------------------ | --------- | -------------------------------------- | ------- | ------------------------------------------------ |
| `qwen3-asr-0.6b`   | stt       | Qwen3-ASR 0.6B, MLX                    | es, en  | Apache-2.0                                       |
| `qwen3-asr-1.7b`   | stt       | Qwen3-ASR 1.7B, MLX                    | es, en  | Apache-2.0                                       |
| `parakeet-v3`      | stt       | Parakeet TDT 0.6B v3, MLX              | es, en  | CC-BY-4.0 (requiere atribución)                  |
| `kokoro`           | tts       | Kokoro 82M v1.0, ONNX en CPU           | es, en  | Apache-2.0                                       |
| `supertonic`       | tts       | Supertonic 3, ONNX en CPU              | es, en  | Pesos OpenRAIL-M (restricciones de uso) · código MIT |

- Kokoro y Supertonic son **una opción cada uno** que elige la voz según el idioma de la sesión (`create(language)` ya recibe el idioma). Así la interfaz muestra un solo «Kokoro» que sirve en ambos idiomas, en vez de duplicar entradas como con Piper. Voces iniciales: Kokoro `ef_dora` (es) y `af_heart` (en); Supertonic una voz femenina por idioma (se elige escuchando las disponibles). Se pueden cambiar después sin tocar la spec.
- `default_for` de las opciones nuevas queda vacío.

### 2. STT nuevos: servicios por segmento propios

Se crean servicios que heredan de `SegmentedSTTService`, igual que `WhisperSTTServiceMLX`: Pipecat les entrega el audio de cada segmento de voz (detectado por el VAD) como WAV, y `run_stt` devuelve un `TranscriptionFrame` con el idioma de la sesión. La inferencia corre en un hilo (`asyncio.to_thread`) para no bloquear el bucle.

- Un módulo `app/stt_mlx.py` con una clase base pequeña (cargar modelo, convertir WAV a `float32` 16 kHz, transcribir) y dos subclases: Qwen3-ASR y Parakeet.
- **Qwen3-ASR:** se usa un puerto MLX de la comunidad. Candidatos: `mlx-qwen3-asr` (Apache-2.0) y `qwen3-asr-mlx` (MIT). Se elige en la primera tarea comprobando, en la versión instalada, que: carga desde una ruta local, acepta el idioma como pista, funciona con los dos tamaños y transcribe un segmento de prueba. Se fija la versión en `uv.lock`. **Elegido: `mlx-qwen3-asr` 0.4.4** (Apache-2.0): carga los pesos oficiales `Qwen/Qwen3-ASR-*` desde la caché local, acepta el idioma (`"Spanish"`/`"English"`) y con 0.6B transcribe una frase en ~0,3 s en el M1 Pro (la primera llamada tarda ~2 s: la absorbe el calentamiento).
- **Parakeet:** `parakeet-mlx` con el modelo `parakeet-tdt-0.6b-v3`. Parakeet detecta el idioma por sí mismo y no acepta forzarlo: se documenta (en una sesión en español, una frase en inglés se transcribirá en inglés, al revés que Whisper forzado).

Alternativas descartadas: Qwen3-ASR con `transformers` en CPU (lento para 0,6–1,7B en tiempo real); Parakeet con el servicio NVIDIA de Pipecat (requiere un servidor Riva/NIM).

### 3. TTS nuevos

- **Kokoro:** `KokoroTTSService` de Pipecat con `model_path` y `voices_path` apuntando a `backend/models/kokoro/`. Así no usa su descarga automática desde GitHub al crear el servicio.
- **Supertonic:** servicio propio `app/tts_supertonic.py` que hereda de `TTSService`: sintetiza la frase con el paquete `supertonic` (en un hilo) y emite el audio en trozos. Se carga desde `backend/models/supertonic/` con la descarga automática desactivada. Pipecat remuestrea a 24 kHz como con Piper.
- Ambos pasan por el `FirstClauseTextAggregator` existente (se aplica a cualquier TTS en `create_services`).

### 4. Calentamiento genérico

`warm_up()` deja de conocer cada motor: cada `ModelOption` gana un `warm_up(service, language)` opcional que hace una inferencia mínima con el servicio ya creado (medio segundo de silencio para STT, una palabra para TTS). Whisper, Piper y Ollama mueven ahí su código actual. Si una opción no lo define, no se calienta y se registra un aviso.

### 5. Disponibilidad

- **Pesos en disco:** cada `check()` comprueba los archivos locales (en la caché de Hugging Face o en `backend/models/…`) sin red. Si faltan: `reason` = «falta descargar el modelo: ejecuta `uv run python -m scripts.download_models`».
- **Hardware:** las opciones MLX comprueban primero `sys.platform == "darwin"` y `platform.machine() == "arm64"`; si no, `reason` = «requiere un Mac con Apple Silicon (MLX)».
- **Dependencias:** los paquetes MLX se declaran con un marcador de plataforma (`sys_platform == 'darwin' and platform_machine == 'arm64'`) para que el backend se instale en otras máquinas. Si el paquete no se puede importar, la opción aparece no disponible con ese motivo.

### 6. Descarga

`scripts/download_models.py` gana los modelos nuevos: Qwen3-ASR 0.6B y 1.7B, Parakeet v3 (Hugging Face), los archivos de Kokoro (`kokoro-v1.0.onnx` y `voices-v1.0.bin`) y Supertonic 3. Admite elegir qué bajar (por ejemplo `--only kokoro`) porque el total ronda 3–4 GB.

### 7. Medición

Cada opción nueva se prueba con el cliente e2e (es y en) y en Chrome, combinada con Qwen3 1.7B y con la otra categoría por defecto, para aislar su efecto. Las medianas se añaden a la tabla del `backend/README.md`.

## Risks / Trade-offs

- **Puertos MLX de terceros** para Qwen3-ASR: pueden quedar sin mantenimiento o cambiar su API → se fija versión y se aísla detrás de la clase base; cambiar de puerto toca un solo archivo.
- **Supertonic:** hay reportes de que Supertone está cerrando y archivando el repositorio → se guardan los pesos en `backend/models/` y se fija la versión del paquete; si desaparece, se quita la opción sin afectar al resto.
- **Licencias:** OpenRAIL-M prohíbe ciertos usos (suplantación sin consentimiento, contenido sin aviso de que es sintético); CC-BY-4.0 exige atribución; build.nvidia.com menciona además una licencia propia de NVIDIA para Parakeet → se indican en el catálogo y en el README; revisar antes de un uso comercial.
- **Memoria:** Qwen3-ASR 1.7B (~3–4 GB en bf16, menos cuantizado) más Qwen3 4B en Ollama puede apretar 16 GB → se documenta y se mide; se prefiere una variante cuantizada si la calidad aguanta.
- **Portabilidad:** los STT nuevos no sirven en un servidor Linux para telefonía → aceptado; ver Non-Goals.
- **Parakeet sin idioma forzado:** puede transcribir en otro idioma si el usuario lo mezcla → documentado.
- **espeak-ng** (fonemizador de Kokoro, GPL) viene incluido por kokoro-onnx → se indica junto a la licencia, como el motor GPL de Piper.

## Notas de implementación

- **Un solo hilo para MLX:** MLX asocia sus *streams* al hilo que los crea; cargar en un hilo y transcribir en otro falla («There is no Stream(cpu, N) in current thread»). Toda la carga e inferencia de Qwen3-ASR y Parakeet pasa por un `ThreadPoolExecutor` de un hilo.
- **Memoria de MLX:** un modelo descartado deja sus búferes en la caché de MLX (≈8 GB tras Qwen3-ASR 1.7B). Se vacía con `mx.clear_cache()` tras cada carga y al cerrar cada sesión.
- **Parakeet en `float32`:** `parakeet-mlx` reinterpreta la STFT con el tipo de la entrada; con `bfloat16` el espectrograma sale con el doble de columnas y falla.
