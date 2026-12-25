# Design

## Context

`app/stt_mlx.py` ya tiene una base que recibe cada segmento de voz, lo transcribe en el único hilo de MLX y devuelve un `TranscriptionFrame`. Qwen3-ASR y Parakeet son subclases.

Medido el 24-12-2026 en este equipo, fuera del proyecto: 28 frases, tres voces sintéticas, con y sin ruido (168 audios por modelo). Solo cuenta el tiempo de transcribir, sin LLM en marcha.

| Modelo | Error es | Error es con ruido | Error en | ms por frase (mediana) | Memoria |
|---|---|---|---|---|---|
| Cohere nano | 1,3 % | 2,0 % | 0,6 % | 65 | 1,1 GB |
| Ribbon 1 (CPU) | 2,3 % | 2,7 % | 1,6 % | 109 | 1,6 GB |
| Orukeet | 3,0 % | 2,7 % | 0,9 % | 99 | 1,9 GB |
| Parakeet v3 | 3,0 % | 2,7 % | 1,2 % | 100 | 1,6 GB |
| Qwen3-ASR 0.6B | 3,3 % | 4,3 % | 2,5 % | 182 | 1,7 GB |
| Whisper small (84 audios) | 5,0 % | 7,0 % | 1,4 % | 719 | 0,7 GB |

También se comprobó:

- Orukeet MLX tiene la misma configuración y los mismos tensores que el Parakeet MLX instalado, y se carga con `parakeet-mlx`.
- Cohere se carga desde una carpeta local con `HF_HUB_OFFLINE=1`. `mlx-audio` 0.6.13, de PyPI, ya lo admite.
- Ribbon 1 y Piper funcionan en el mismo proceso, aunque cada uno usa su propia copia de ONNX Runtime.

No se ha probado con voz real ni dentro de una sesión.

## Goals / Non-Goals

**Goals:**

- Que cada modelo se use como los demás: se elige en la interfaz, se descarga con el script y no toca la red en las sesiones.
- Reutilizar el servicio por segmentos en vez de copiarlo.

**Non-Goals:**

- Un sistema general para cargar cualquier modelo de Hugging Face.
- Mejorar la precisión de los modelos.

## Decisions

### 1. Cohere con `mlx-audio`

Subclase de la base MLX que llama a `generate(audio, language=...)` con el idioma de la sesión, en modo literal (el predeterminado).

- *`transformers` con PyTorch, con los pesos oficiales:* más pesado y otra vía de GPU distinta de la que ya usa el proyecto.

### 2. Orukeet con el servicio de Parakeet

Es la misma arquitectura: solo cambia la ruta de los pesos. La fábrica de Parakeet recibirá el repositorio como argumento.

- *ONNX oficial con `sherpa-onnx`:* evita la conversión de un tercero, pero usa CPU y no aprovecha el código existente.

### 3. Ribbon 1 con `sherpa-onnx`, en CPU

Se usa el archivo ONNX oficial `sherpa-onnx-ribbon-1-int8`, el que su autor recomienda para CPU, con cuatro hilos. No compite por la GPU con el LLM y funciona fuera de Apple Silicon.

- *Core ML:* sería más rápido según su autor, pero no hay un cargador de Python; necesita Swift.

La base por segmentos se separa de MLX: la común decide cuándo y cómo se publica la transcripción, y cada familia pone su hilo de ejecución. MLX conserva el suyo único; Ribbon 1 usa otro.

### 4. Versiones fijadas

Orukeet MLX y Cohere MLX son conversiones de terceros. El script descarga una revisión concreta y la comprobación de disponibilidad busca esa misma:

| Modelo | Repositorio | Revisión |
|---|---|---|
| Orukeet | `itsreidar/orukeet-mlx` | `17894066e1d148997bfc93a4d41c605ca1b0475d` |
| Cohere nano | `mlx-community/cohere-transcribe-2.0-nano-bf16` | `c1deba980735741aa1bbfc82dd915a97aeb04154` |
| Ribbon 1 | `OpenWhispr/ribbon-1` | `54e728bc1eaa755c71c825240fd751088f534d08` |

Una muestra de tensores de las dos conversiones coincide con los pesos oficiales (Orukeet, salvo el redondeo a 16 bits). Ribbon 1 se comprueba además con su SHA-256 publicado, `fddc7856f0d0bba14ce162963c0cb56001d0f1358c6fb56eb475161bf5e1c39c`, antes de extraerlo en `models/ribbon/`.

### 5. El aviso de idioma va en el nombre

Por ejemplo, «Orukeet (detecta idioma)». La interfaz ya muestra el nombre, así que no hacen falta un campo nuevo ni cambios en ella. Los nombres nuevos y el de Parakeet se acortan, sin el motor (MLX, ONNX), porque a 390 px caben unos 29 caracteres y el aviso se cortaba.

- *Un campo `detects_language` en la API:* más limpio si la interfaz tuviera que actuar según él, pero hoy solo hay que mostrarlo.

## Risks / Trade-offs

- [La AGPL de Ribbon 1 puede obligar a publicar el código si se ofrece el servicio por red] → Se indica en el catálogo y en el README. La descarga con `--only` permite no instalarlo.
- [`mlx-audio` añade `transformers` y otras dependencias] → Se importa solo al elegir Cohere. Se comprueba que las opciones actuales siguen funcionando después de `uv sync`.
- [La GPU compartida con el LLM reduce la ventaja medida] → Se mide en sesiones completas antes de recomendar un valor por defecto.
- [Frases cortas en español transcritas en inglés con Orukeet y Ribbon 1] → Aviso en el nombre; Cohere y Qwen3-ASR fijan el idioma.
- [Un tercero borra o cambia su conversión] → La revisión fijada evita cambios silenciosos; si desaparece, la descarga falla con un error claro y los modelos ya descargados siguen funcionando.
- [Memoria justa en 16 GB con el 4B] → Se mide con Orukeet, el que más ocupa de los tres.
