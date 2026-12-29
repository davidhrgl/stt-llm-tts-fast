# Proposal

## Why

Generar un audio tarda desde menos de un segundo hasta casi un minuto, según la voz y el texto. La pantalla solo decía «Generando el audio…», sin mostrar cuánto falta.

## What Changes

- Antes de generar se indica cuánto tardará, aproximadamente.
- Mientras se genera hay una barra de progreso con el tiempo que falta.
- La estimación se corrige con lo que tarda de verdad cada voz en ese equipo.

Fuera de alcance: cancelar una generación en curso, y el progreso al clonar una voz.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `web-console`: progreso en «Generar audio».

## Impact

Solo la interfaz: `src/speech-progress.ts`, `src/cloning.ts`, `index.html` y `src/style.css`.
