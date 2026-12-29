# Proposal

## Why

El agente solo puede hablar con las voces que trae cada modelo de TTS. El usuario quiere que hable con la suya: grabar un fragmento corto, convertirlo en una voz reutilizable y elegirla como un TTS más, sin que su audio salga de la máquina. También quiere un módulo propio donde clonar voces y generar audio con ellas, al estilo de Voicebox o GPT-SoVITS, sin tener que abrir una conversación.

## What Changes

- **Voces clonadas:** a partir de un fragmento de 5 a 30 segundos, grabado o subido, se crea una voz con nombre. Es un perfil pequeño que se guarda en disco y se reutiliza en cualquier sesión; no se entrena ningún modelo.
- **TTS con esa voz:** cada voz creada aparece como una opción de TTS en el catálogo, en español e inglés, y se usa en las conversaciones como cualquier otra.
- **Motor nuevo:** Qwen3-TTS 0.6B Base (Apache-2.0, 2,0 GB), que clona una voz a partir del audio y de su transcripción. Requiere Apple Silicon.
- **API de voces:** crear, listar, corregir, borrar y generar audio a partir de un texto.
- **Módulo «Clonación»:** una sección independiente en la barra lateral, separada de la conversación, con tres partes: clonar una voz (grabar o subir), biblioteca de voces (escuchar el original, editar, borrar, usar en la conversación) y generar audio (escribir un texto, elegir voz e idioma, escuchar y descargar).
- **Consentimiento y privacidad:** crear una voz exige confirmar que es propia o que se tiene permiso. Los fragmentos se guardan solo en la máquina y fuera de git.
- **Medición previa:** antes de construir el módulo se prueba el motor en este equipo con la voz del usuario. Si no alcanza los mínimos de `design.md`, el cambio se detiene y se revisa el motor.

Fuera de alcance:

- Que Piper, Kokoro o Supertonic hablen con la voz clonada. Requiere convertir su audio (OpenVoice V2) y puede ser otro cambio.
- Entrenar o ajustar un modelo con muchas grabaciones.
- Guardar en disco los audios generados: se conservan mientras la página está abierta y se pueden descargar.
- Combinar varios fragmentos en una misma voz.
- Cambiar los valores por defecto: Piper sigue siéndolo.
- Clonar voces fuera de Apple Silicon, marcas de agua, y exportar o compartir perfiles de voz.

## Capabilities

### New Capabilities

- `voice-cloning`: crear voces a partir de un fragmento de audio, gestionarlas, generar audio y conversar con ellas, con consentimiento y sin sacar el audio de la máquina.

### Modified Capabilities

- `model-catalog`: la categoría `tts` incluye, además de los modelos fijos, una opción por cada voz clonada.
- `voice-session`: el agente descarta su propia voz cuando vuelve por el micrófono.
- `web-console`: la barra lateral pasa a tener dos módulos, «Voz» y «Clonación».

## Impact

- **Backend:** módulos nuevos para los perfiles y para el servicio de TTS; rutas `/voices` en `app/main.py`; `app/registry.py` combina las opciones fijas con las voces.
- **Frontend:** sección nueva en `index.html`, navegación entre módulos, su lógica en `src/` y `/voices` en el proxy de Vite.
- **Dependencias:** ningún motor nuevo, porque `mlx-audio` ya está instalado. `python-multipart` y `av`, que hoy llegan a través de otros paquetes, pasan a declararse.
- **Descarga:** 2,0 GB más en `scripts/download_models.py`.
- **Datos:** carpeta `backend/voices/`, ignorada por git.
- **Memoria y GPU:** el motor comparte la GPU con el LLM y con los STT de MLX.
