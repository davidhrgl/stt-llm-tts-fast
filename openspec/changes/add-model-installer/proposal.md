# Proposal

## Why

Quien clona el repositorio tiene que reunir a mano las herramientas, las voces de Piper, los modelos de Ollama y unos 16 GB de modelos de voz, sin saber cuáles necesita. El README tampoco muestra cómo es la aplicación.

## What Changes

- `setup.sh` comprueba las herramientas, instala las dependencias y pregunta qué modelos descargar.
- `scripts.download_models` incluye también Piper y los modelos de Ollama. Sin argumentos muestra la lista y pide confirmación; antes lo descargaba todo.
- `start-dev.sh` avisa si faltan las voces de Piper en lugar de negarse a arrancar.
- El README explica las funciones, la instalación y el uso, con un video y capturas.

Fuera de alcance: instalar las herramientas del sistema (uv, Node.js y Ollama), borrar modelos descargados, y Linux o Windows.

## Capabilities

### New Capabilities

- `project-setup`: preparar el proyecto desde cero y elegir los modelos.

### Modified Capabilities

Ninguna.

## Impact

`setup.sh`, `start-dev.sh`, `backend/scripts/download_models.py`, sus pruebas, los motivos de `app/registry.py`, los README y `docs/media/`.
