# Design

## Context

- `app/registry.py` guarda el catálogo en la lista fija `OPTIONS`. Las voces clonadas se crean mientras el backend está en marcha, así que el catálogo debe admitir opciones que no están en esa lista.
- Todo lo que usa MLX corre en `MLX_EXECUTOR`, un único hilo (`app/stt_mlx.py`), y `release_mlx_memory()` devuelve la memoria al cerrar la sesión.
- `app/tts_supertonic.py` es el ejemplo de TTS propio, pero sintetiza la frase entera antes de entregar audio.
- El backend solo escucha en `localhost` y no tiene usuarios ni base de datos.

Revisado en el código de `mlx-audio` 0.6.13, ya instalado (leído, sin ejecutar):

- Qwen3-TTS Base clona con `generate(text, ref_audio=…, ref_text=…, lang_code=…)`. Admite **una sola** referencia.
- Con `stream=True` entrega el audio por partes cada `streaming_interval` segundos.
- Guarda en memoria la referencia ya codificada: solo la primera frase de cada carga paga ese paso.
- `lang_code` espera el nombre del idioma (`spanish`, `english`). Con `es` no falla: ignora el idioma en silencio.
- Por defecto genera hasta 4096 pasos, unos 5 minutos de audio, si el modelo no encuentra el final de la frase.

**Sin medir en este equipo:** parecido, tiempo hasta el primer audio, velocidad y memoria. Por eso la primera tarea es una prueba con criterios de parada.

## Goals / Non-Goals

**Goals:**

- Que una voz clonada se comporte como cualquier otro TTS: catálogo, calentamiento, métricas e interrupciones, sin cambiar `POST /session`.
- Empezar a sonar antes de terminar de sintetizar la frase.
- Poder cambiar el motor sin tener que volver a grabar las voces.

**Non-Goals:**

- Una interfaz genérica para varios motores de clonación. Habrá uno.
- Garantizar la meta de 800 ms: se mide y se documenta.

## Decisions

### 1. Motor: Qwen3-TTS 0.6B Base, 8 bits, con `mlx-audio`

Repositorio `mlx-community/Qwen3-TTS-12Hz-0.6B-Base-8bit`, revisión `50f45ef0047cde7e84c2ef04326acb8ada2436a7`, Apache-2.0, 2,0 GB. No añade ningún motor al proyecto y clona directamente en español e inglés.

- *OpenVoice V2 detrás de los TTS actuales (MIT, 131 MB):* copia el timbre, pero no el acento ni la entonación, y añade un paso a cada frase. Sus dependencias son incompatibles con las del proyecto y habría que portar el convertidor. Queda como posible cambio posterior.
- *GPT-SoVITS:* no admite español.
- *MOSS-TTS-Nano (ONNX, CPU):* más ligero y no usa la GPU. Es la primera alternativa si Qwen3-TTS no pasa la prueba.
- *Qwen3-TTS 1.7B:* 3,1 GB y más lento; demasiado junto al LLM en 16 GB.

### 2. Prueba previa con criterios de parada

Un script mide el motor con un fragmento real del usuario y `qwen3-4b` cargado en Ollama. Se continúa solo si se cumple todo:

| Criterio | Mínimo |
|---|---|
| Parecido e inteligibilidad, según el usuario, en 5 frases en español | Aprobado |
| Primer audio de una frase, mediana en caliente | ≤ 800 ms |
| Tiempo de síntesis / duración del audio | ≤ 0,8 |
| Memoria | Sin crecimiento sostenido de swap en 10 frases |

El límite de 800 ms es del orden de Kokoro y Supertonic (0,55–0,77 s). Con él, el turno completo probablemente superará la meta de 800 ms, igual que con ellos. Por encima de 0,8 en velocidad habría cortes al hablar en cuanto el LLM use la GPU.

**Resultado de rendimiento (25-12-2026, M1 Pro 16 GB).** Medido con una voz sintética de Piper de 14,5 s como referencia, partes de 0,32 s y `qwen3-4b` cargado. No se ha repetido con la voz del usuario.

| Situación | Frases | Primer audio, mediana (máx.) | Síntesis / duración, mediana (máx.) | Swap |
|---|---|---|---|---|
| LLM cargado, en reposo | 14 | 498 ms (711) | 0,64 (0,72) | −376 MB |
| LLM generando sin parar | 7 | 926 ms (999) | 1,10 (1,27) | −328 MB |

Pico de MLX: 3,6 GB. Primera síntesis en frío: 3,0–6,2 s, así que el calentamiento es imprescindible. Con el LLM en reposo se cumplen los mínimos de velocidad y memoria. Mientras el LLM genera, no: la síntesis va más lenta que el audio y puede haber cortes. En la conversación completa, el primer audio tarda ~1,2 s y el total, ~2,7 s, frente a 1,5 s con Piper.

**Con un STT de MLX (Parakeet) se pierden turnos**: comparten hilo y GPU. La combinación recomendada es Whisper small. Las medidas están en `backend/README.md`.

**Parecido: aprobado (29-12-2026).** El usuario grabó su voz en el módulo ya construido, la probó y dio el resultado por correcto.

Si no se cumple, se anota el resultado aquí y se decide con el usuario antes de seguir. Los perfiles, la API y la interfaz no dependen del motor.

### 3. La voz es un perfil, no un modelo entrenado

`app/voices.py` guarda cada voz en `backend/voices/<id>/`:

- `reference.wav`: el fragmento en mono, 24 kHz y 16 bits (30 s ocupan 1,4 MB).
- `voice.json`: `id`, nombre, transcripción, duración, fecha de creación y fecha del consentimiento.

El `id` lo genera el servidor (hexadecimal) y se valida antes de usarlo en una ruta. La carpeta se escribe con otro nombre y se renombra al final, para que un fallo no deje una voz a medias.

- *Guardar solo la referencia codificada:* sería algo más privado, pero ataría cada voz a este motor y dependería de partes internas de `mlx-audio`.
- *SQLite:* innecesario para unas pocas voces en una máquina.

### 4. Opciones dinámicas en el catálogo

Cada voz se convierte en una `ModelOption` con `id` `voice-<id>` y nombre «<nombre> (clonada)». Una función `options()` devuelve `OPTIONS` más las voces, y la usan `catalog()` y `get_option()`. `check` comprueba los archivos de la voz, Apple Silicon y el modelo, incluida la carpeta `speech_tokenizer/`, sin la cual no puede clonar.

- *Una única opción «Mi voz» con otro selector de voz:* obliga a cambiar `POST /session`, las métricas y la interfaz.

### 5. Servicio de TTS por partes

`app/tts_qwen3.py`, subclase de `TTSService`. La síntesis ocupa el hilo de MLX y pasa cada parte a Pipecat mediante una cola, con un `streaming_interval` inicial de 0,32 s que se ajusta en la prueba previa.

- **Interrupción:** al cancelarse `run_tts` se activa una señal que el hilo revisa entre partes. Sin ella, la síntesis cancelada seguiría ocupando el hilo y retrasaría la transcripción del usuario.
- **Memoria:** se vacía la caché de MLX después de cada frase. Sin eso, el proceso crecía hasta 5,8 GB o más y no bajaba durante la sesión.
- **Límite de duración:** `max_tokens` proporcional al texto, con margen amplio, para que una síntesis que no termina no bloquee la conversación.
- **Calentamiento:** sintetiza una palabra con la voz elegida, lo que deja la referencia ya codificada.

### 6. Preparación del fragmento

Se decodifica con PyAV, que ya está instalado y lee los formatos de los navegadores. Se comprueban duración, volumen (RMS mínimo 0,01, el valor de voicebox) y saturación. No se aplica reducción de ruido: puede alterar el timbre. Al decodificar se corta al superar la duración máxima, para que un archivo comprimido no agote la memoria.

En el navegador se graba sin cancelación de eco, supresión de ruido ni ganancia automática, por el mismo motivo.

### 7. Transcripción

La transcripción forma parte de la referencia: si no coincide con el audio, la clonación empeora. Al grabar, el usuario lee un texto conocido, así que no hace falta reconocerlo. Al subir un archivo sin texto se usa Whisper small, el STT por defecto, en CPU. Siempre se puede corregir.

### 8. Generar audio

`POST /voices/{id}/speech` carga el motor, sintetiza hasta 1000 caracteres, devuelve un WAV y libera la memoria. El texto se divide en trozos de hasta 200 caracteres por el final de las frases y se une con una pausa corta: con textos largos de una vez, el modelo pierde estabilidad. Se rechaza con una sesión activa. Usa el mismo bloqueo que el inicio de sesión, para que no se carguen a la vez dos copias del modelo.

- *Mantener el modelo cargado entre audios:* más rápido, pero deja 2 GB ocupados sin que se use.
- *Guardar los audios generados en el servidor:* obliga a gestionar otra carpeta con datos personales. Se quedan en la página y se descargan.

### 9. «Clonación» como módulo de la barra lateral

Una vista propia (`#clonacion`) junto a «Voz» (`#voz`), en la misma página. La dirección guarda el módulo, así que se puede recargar, volver atrás y enlazar. Al cambiar de módulo la conversación sigue en marcha. Con «Voz» oculta, la banda no se dibuja y no compite por la GPU con la síntesis.

- *Ventana dentro de «Voz»:* fue la primera versión y se descartó a petición del usuario: escondía el módulo y lo ataba a la conversación.
- *Página HTML aparte:* al cambiar de módulo se cortaría la conversación.

### 10. Eco del agente en el servidor

Al probar el módulo en Safari, el agente se tomaba a sí mismo por el usuario. Medido el 29-12-2026 en Safari 27.3 con los altavoces del Mac: la cancelación de eco está activa y deja el eco entre −50 y −95 dB, pero se le escapan ráfagas de unos −25 dB.

El backend sabe qué está sonando, así que un filtro de entrada (`app/echo.py`) busca con qué retraso encaja mejor el micrófono con lo enviado y mide su coherencia. Si es alta, es eco y se cambia por silencio. Mientras suena el agente, y 1 s después, el micrófono se retrasa 250 ms para poder decidir.

- *Ignorar el micrófono mientras habla el agente:* más simple, pero impide interrumpirlo.
- *Comparar el texto transcrito con lo que dijo el agente:* el STT trabaja por segmentos, así que cada interrupción esperaría a que el usuario terminara la frase.
- *Comparar la energía por bandas:* probado y descartado; no separa bien el eco de otra voz.
- *AEC3 de WebRTC en el servidor:* añade una dependencia, y está pensado para un eco continuo, no para lo que deja otra cancelación.

Además, en Safari el micrófono sin procesar puede entregar silencio si la página ya lo usó con cancelación de eco. «Clonación» lo comprueba antes de grabar y, si pasa, lo pide con el tratamiento normal.

## Risks / Trade-offs

- [El motor es lento o la voz no se parece] → Prueba previa con criterios de parada, antes de construir nada más.
- [La síntesis y los STT de MLX comparten hilo y GPU] → Señal de cancelación entre partes. Se mide con Whisper (CPU) y con un STT de MLX, y se documenta la combinación recomendada.
- [Memoria justa en 16 GB con `qwen3-4b`] → Se mide el pico; no se genera audio durante una sesión.
- [El tono puede variar entre frases, porque el modelo genera con azar] → Se escucha en la prueba previa y, si molesta, se reduce la temperatura.
- [Suplantación con la voz de otra persona] → Consentimiento obligatorio, aviso en el catálogo y uso solo local. No lo impide técnicamente.
- [La voz es un dato biométrico] → Se guarda solo en local y fuera de git, y borrar elimina todos los archivos. No se cifra: queda protegida por la cuenta del equipo.
- [La conversión de `mlx-community` es de terceros] → Revisión fijada, como en Cohere y Orukeet.

## Migration Plan

Todo es aditivo. Sin voces creadas, el catálogo y las sesiones quedan como hoy. Para revertir basta con quitar el código; `backend/voices/` se puede borrar a mano.
