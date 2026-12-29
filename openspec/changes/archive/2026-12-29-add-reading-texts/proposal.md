# Proposal

## Why

El único texto para grabar no tiene números y siempre da el mismo tipo de fragmento. Con textos variados se pueden grabar varios fragmentos y quedarse con la voz que mejor suene.

## What Changes

«Clonar una voz» ofrece cuatro textos en un selector, «Texto para leer»:

| Texto | Qué aporta al fragmento |
|---|---|
| Paseo con números | El texto anterior, ampliado con una distancia, una duración y un precio |
| Fechas y cantidades | Fecha, hora, porcentaje, miles y un número dicho cifra a cifra |
| Conversación animada | Exclamaciones, preguntas y cambios de tono |
| Explicación tranquila | Ritmo pausado, con medidas y tiempos |

- La transcripción se rellena con el texto leído, sin tocar lo que haya escrito el usuario.
- Al terminar una grabación queda elegido el texto siguiente, para grabar otro fragmento.
- Si la grabación se corta a los 30 segundos, se pide ajustar la transcripción.

Fuera de alcance: unir varios fragmentos en una sola voz, que es el cambio `add-multi-clip-cloning`.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `web-console`: elegir el texto que se lee al grabar.

## Impact

Solo la interfaz: `src/voices.ts`, `src/cloning.ts`, `index.html` y el README. El backend no cambia, y las voces ya creadas tampoco.
