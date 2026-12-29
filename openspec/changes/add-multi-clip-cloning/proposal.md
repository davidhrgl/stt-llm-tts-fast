# Proposal

## Why

Al clonar solo se conserva la última grabación: si no gusta hay que repetirla encima, y no se pueden aprovechar varias. El usuario quiere guardar varias grabaciones, eliminar las que no le gusten y elegir cuáles forman su voz.

## What Changes

- Cada grabación o archivo se añade a una lista, donde se puede escuchar, corregir su texto, elegir y eliminar.
- Una voz se crea con todos los audios elegidos, hasta 50 segundos en total. El módulo muestra cuánto suman.
- `POST /voices` acepta varios audios, cada uno con su transcripción. Con uno funciona como hasta ahora.
- Cada voz indica con cuántos audios se creó.
- Los botones de Clonación siguen la guía de componentes (primario, secundario, contorno y deshabilitado): antes se perdían sobre las tarjetas.
- Al terminar una grabación queda propuesto el texto siguiente.

Fuera de alcance:

- Conservar en disco las grabaciones que no se usan: son datos biométricos. Viven en la página y se pierden al recargarla.
- Añadir o quitar audios de una voz ya creada: se crea otra.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `voice-cloning`: crear una voz con varios audios.
- `web-console`: lista de grabaciones para clonar.

## Impact

- Backend: `app/voices.py` y `app/main.py`.
- Frontend: `src/cloning.ts`, `src/voices.ts`, `index.html` y `src/style.css`.
- Las voces existentes no cambian.
