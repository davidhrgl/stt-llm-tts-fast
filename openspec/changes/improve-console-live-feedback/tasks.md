# Tasks

## 1. Transcripción parcial en el backend

- [x] 1.1 Emitir parciales en `app/stt_segmented.py` mientras el segmento está abierto (primero al segundo, luego cada 700 ms, nunca dos a la vez, hasta 12 s); verificar con un modelo falso que llegan antes del fin de voz
- [x] 1.2 Descartar el parcial que termina tras el fin de voz y tolerar los fallos; verificar con pruebas que después del definitivo no sale ningún provisional y que un fallo no emite `ErrorFrame`
- [x] 1.3 Añadir `supports_partials` al catálogo y desactivarlos con voz clonada y STT de MLX; verificar con pruebas del registro, del pipeline y de que `TurnTimer` y el contexto del LLM ignoran los provisionales
- [x] 1.4 Medir con el cliente e2e `stt_ms` y `total_ms`, con y sin parciales, en cohere-nano, parakeet-v3, ribbon-1 y qwen3-asr-1.7b, también con una tarea en segundo plano; verificar que la mediana de `stt_ms` no sube más de 50 ms y anotar el resultado en `backend/README.md`

## 2. Conversación como dictado

- [x] 2.1 Crear `src/dictation.ts` con la escritura por tiempo, el prefijo común, la cola de frases y el ajuste de ritmo; verificar con Vitest corrección, dos frases seguidas, interrupción y pestaña en segundo plano
- [x] 2.2 Conectar el mensaje del usuario: «escuchando», parciales, definitivo y retirada si no hay palabras; verificar en el navegador con un STT rápido y con Whisper
- [x] 2.3 Conectar el mensaje del agente a `segment_id` y `spoken_status`, sin romper los avisos ni los gráficos de las tareas; verificar en el navegador una respuesta de varias frases, una interrupción y una tarea en segundo plano
- [x] 2.4 Añadir el anuncio único para lectores de pantalla, el movimiento reducido y el desplazamiento que respeta la relectura; verificar con el árbol de accesibilidad y emulando la preferencia

## 3. Gráfico de latencia

- [x] 3.1 Definir los objetivos por medida en `src/catalog.ts`; verificar con Vitest que cuadran con la meta de 800 ms
- [x] 3.2 Crear `src/latency-chart.ts` con la ventana de 20 turnos, la escala y los huecos; verificar con Vitest cero turnos, 25 turnos, un valor extremo y medidas vacías
- [x] 3.3 Dibujar las cinco gráficas con línea objetivo, último valor y detalle por puntero y teclado; verificar en el navegador que crecen turno a turno y se vacían en una sesión nueva
- [x] 3.4 Ajustar la tarjeta a cada ancho y modo; verificar con capturas a 390, 1440 y 2560×1080, en claro y oscuro, y que «sobre objetivo» se distingue en escala de grises

## 4. Modelos de clonación en el backend

- [x] 4.1 Añadir `CLONING_MODELS` y la clave `cloning` de `GET /models`; verificar con pruebas del modelo por defecto y del motivo cuando falta la descarga
- [x] 4.2 Guardar `model` en cada voz y aceptarlo en `POST` y `PATCH /voices`; verificar con pruebas una voz antigua sin el campo, un modelo desconocido y un cambio de modelo
- [x] 4.3 Usar el modelo de la voz al generar audio y en la sesión, sin sustituirlo si falta; verificar con pruebas y generando un audio real con una voz existente
- [x] 4.4 Documentar en `backend/README.md` los campos nuevos y cómo registrar otro modelo; verificar que el ejemplo de `curl` funciona

## 5. Módulo «Clonación»

- [x] 5.1 Añadir el selector de modelo con licencia y motivo en «Clonar una voz»; verificar en el navegador con el catálogo real y con otro simulado de dos modelos
- [x] 5.2 Mostrar el modelo en la biblioteca, en la edición y en «Generar audio»; verificar en el navegador que cambiarlo se conserva al recargar
- [x] 5.3 Rehacer la distribución en una, dos y tres columnas, con controles táctiles de 44 px; verificar con capturas a 390, 768, 1024, 1440, 1920, 2560 y 3440 px que no hay desplazamiento horizontal ni texto cortado

## 6. Comprobación conjunta

- [x] 6.1 Ejecutar las pruebas del backend, `npm test`, `npm run build` y `openspec validate improve-console-live-feedback --strict`; verificar que todo pasa
- [ ] 6.2 El usuario conversa con micrófono real, con Whisper y con un STT rápido; verificar que el dictado le resulta fluido y que el gráfico sigue los turnos

## Workflow follow-up

- Archivar el cambio cuando las tareas estén completas.
- Valorar otro cambio para añadir Qwen3-TTS 1.7B u otro modelo de clonación.
- Valorar otro cambio para que un STT rápido sea el valor por defecto.
