# Proposal

## Why

«Generar audio» solo ofrece voces clonadas. Los TTS de «Voz» (Piper, Kokoro y Supertonic) ya están instalados y también sirven para convertir un texto en audio, sin tener que clonar nada.

## What Changes

- «Generar audio» permite elegir cualquier TTS del catálogo, además de las voces clonadas, en dos grupos.
- La biblioteca muestra solo las voces clonadas. Al principio incluía también las del catálogo; se quitaron a petición del usuario.
- Nuevo `POST /speech`, que genera el audio con un TTS de serie.

Fuera de alcance: añadir motores o voces nuevas, y elegir entre las distintas voces internas de Kokoro o Supertonic.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `voice-cloning`: generar audio con un TTS de serie.
- `web-console`: voces del catálogo en «Generar audio».

## Impact

- Backend: `app/main.py`, `app/session.py`, `app/registry.py`, `app/voices.py`.
- Frontend: `src/cloning.ts`, `src/voices.ts`, `src/main.ts`, `index.html`, `src/style.css` y el proxy de Vite.
- Sin dependencias ni descargas nuevas.
