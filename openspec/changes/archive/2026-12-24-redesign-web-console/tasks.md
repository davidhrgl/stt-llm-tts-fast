# Tasks

## 1. Base visual

- [x] 1.1 Añadir `@fontsource/ibm-plex-mono` (pesos 300, 400, 500 y 700, subconjunto latino) y los seis iconos como SVG en línea; verificar con `npm run build` y que la pestaña de red no muestra peticiones fuera de `localhost`
- [x] 1.2 Portar las variables, el fondo con fugas de luz y los componentes de `design/stitch/estilos.css` a `src/style.css`; verificar que los colores calculados de fondo, texto, tarjeta y acción coinciden con la tabla de la decisión 2 en los dos modos
- [x] 1.3 Anotar en `frontend/README.md` las licencias de la tipografía (OFL-1.1) y de los iconos (Apache-2.0); verificar contra el archivo LICENSE de cada paquete

## 2. Estructura y tema

- [x] 2.1 Rehacer `index.html` con el marcado de la v4 sin datos de ejemplo, conservando los `id` que usa `main.ts`; verificar que la página carga el catálogo y que `npm run typecheck` pasa
- [x] 2.2 Crear `src/theme.ts` y el script de `<head>` (preferencia del sistema, botón y elección guardada); verificar con pruebas de la función que decide el tema y recargando en cada modo sin parpadeo
- [x] 2.3 Comprobar la distribución a 390, 1440, 2560×1080 y 3440×1440 px; verificar con capturas junto a las de `references/` y que no hay desplazamiento horizontal de la página

## 3. Sesión y conversación

- [x] 3.1 Adaptar los selectores: `fillSelect` reemplaza solo las `<option>`, con licencia completa, motivo de no disponible y candado durante la sesión; verificar con el cambio de idioma y con Ollama apagado que las opciones y los motivos son correctos
- [x] 3.2 Adaptar el botón de sesión, la etiqueta de estado y el aviso de error (decisión 10); verificar los estados desconectada, conectando, lista y error, incluidos backend apagado y micrófono denegado
- [x] 3.3 Adaptar la conversación: mensajes del usuario a la derecha y del agente a la izquierda, cursor mientras responde, mensaje inicial vacío y combinación en uso al pie; verificar con una sesión real de tres turnos

## 4. Métricas

- [x] 4.1 Añadir las tarjetas de medianas con el número de turnos y «–» sin datos; verificar con una prueba que reciben los mismos valores que `summarize()`
- [x] 4.2 Añadir a la tabla las etiquetas «En meta», «Sobre meta» e «Incompleto»; verificar con pruebas para 650, 800, 1200 ms y un turno incompleto

## 5. Banda y voz

- [x] 5.1 Portar `mobius.js` a `src/mobius.ts` sin el bucle de demostración, con salida segura sin WebGL2 y pausa con la pestaña oculta; verificar en los dos modos los tres registros contra las capturas, y que con WebGL2 desactivado la página funciona
- [x] 5.2 Crear `src/voice-level.ts` con el cálculo de `pitch` y `level`; verificar con pruebas: silencio, señal grave, media y aguda, y vuelta a la calma
- [x] 5.3 Conectar el analizador a la pista del agente; verificar en una sesión real que la banda se mueve solo cuando el agente suena, que el audio no se oye doble y que se calma al interrumpirlo
- [x] 5.4 Ajustar las ganancias por zona con Piper, Kokoro y Supertonic en español e inglés; verificar que cada voz recorre al menos cinta y costillas, y anotar los valores en `design.md`
- [x] 5.5 Añadir `voiceNotice()` y el aviso sobre la banda; verificar con pruebas de todas las combinaciones de estado, agente hablando y silenciado

## 6. Micrófono

- [x] 6.1 Añadir el botón de silenciar con sus tres aspectos (desactivado, activo y silenciado) y reinicio en cada sesión; verificar que solo se habilita con el estado «Lista» y que su nombre accesible cambia
- [x] 6.2 Comprobar el silenciado en una sesión real: hablar silenciado no crea turnos, reactivar funciona y silenciar a mitad de frase no deja el turno abierto; verificar en la conversación y en el log del backend

## 7. Integración

- [x] 7.1 Revisar la accesibilidad en los dos modos: teclado, foco, nombres, contraste de 4,5:1, movimiento y transparencia reducidos; verificar con una lista de cada comprobación y su resultado
- [x] 7.2 Comparar la latencia con la banda activa y parada (cinco turnos cada una, misma combinación) y medir los fps a 1440 y 3440 px; verificar que la mediana total no sube más de un 5 % y anotar los datos en `frontend/README.md`
- [x] 7.3 Hacer una sesión completa en Chrome en español y otra en inglés, cambiando de modo a mitad; verificar que el audio no se corta y que todas las peticiones van a `localhost`
- [x] 7.4 Actualizar `frontend/README.md` (uso, modos, micrófono, etiquetas de la tabla) y el README raíz; verificar que ya no describen los colores ni la distribución anteriores
- [x] 7.5 Ejecutar `openspec validate redesign-web-console --strict`, `npm test`, `npm run typecheck` y `npm run build`; verificar que todo pasa
