# Proposal

## Why

En una sesión larga, los mensajes, tareas y turnos antiguos compiten con los recientes, que son los que importan. Además, la banda no deja claro si el sistema está oyendo al usuario.

## What Changes

- La conversación, las tareas y la tabla de latencia difuminan lo más antiguo hacia su borde. Al desplazarse se lee nítido.
- La tabla de latencia pone el turno más reciente arriba y se desplaza dentro de su panel, con la cabecera y la mediana fijas.
- La banda se pone verde mientras el usuario habla. Con el agente y en silencio conserva sus colores.

Fuera de alcance: difuminar los paneles de «Clonación».

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `web-console`: difuminado de lo antiguo, orden de la tabla y color de la banda.

## Impact

Solo la interfaz: `src/fade.ts`, `src/voice-level.ts`, `src/mobius.ts`, `src/main.ts`, `index.html` y `src/style.css`.
