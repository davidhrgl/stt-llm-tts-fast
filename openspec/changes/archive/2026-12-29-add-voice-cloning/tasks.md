# Tasks

## 1. Prueba previa del motor (decide si se continúa)

- [x] 1.1 Fijar el repositorio y la revisión de Qwen3-TTS en `app/registry.py` y añadir `qwen3-tts` a `scripts/download_models.py`; con la aprobación del usuario para bajar 2,0 GB, verificar que se descarga y que se carga con `HF_HUB_OFFLINE=1`
- [x] 1.2 Añadir `backend/voices/` a `.gitignore` y guardar ahí un fragmento de 10 a 15 s grabado por el usuario, con su transcripción; verificar que `git status` no lo muestra
- [x] 1.3 Crear `scripts/check_voice_clone.py`, que sintetiza 5 frases en español y 2 en inglés con ese fragmento y mide primer audio, velocidad y memoria con `qwen3-4b` cargado; verificar que guarda los WAV e imprime las medianas
- [x] 1.4 El usuario escucha los WAV y se comparan las medidas con los criterios de la decisión 2; verificar que el resultado queda anotado en `design.md`. **Si no se cumplen, detenerse y decidir con el usuario**

## 2. Perfiles de voz

- [x] 2.1 Declarar `python-multipart` y `av` en `pyproject.toml`; verificar con `uv sync` y con las pruebas existentes
- [x] 2.2 Implementar en `app/voices.py` la decodificación a WAV mono de 24 kHz y la validación de duración, volumen y saturación; verificar con pruebas que cubren audio válido, corto, largo, en silencio, saturado y un archivo que no es audio
- [x] 2.3 Implementar guardar, listar, corregir y borrar perfiles, con `id` validado y escritura atómica; verificar con pruebas que cubren la recarga desde disco, un `id` con `../` y un fallo a mitad de la escritura
- [x] 2.4 Implementar la transcripción con Whisper small cuando falta el texto; verificar con una prueba que usa un modelo falso y con un WAV real en español

## 3. API de voces

- [x] 3.1 Añadir `GET`, `POST`, `PATCH` y `DELETE` de `/voices` en `app/main.py`, con consentimiento obligatorio y límite de 20 MB; verificar con pruebas de cada respuesta, incluidos los errores 4xx y el 404
- [x] 3.2 Documentar las rutas y la carpeta `voices/` en `backend/README.md`; verificar ejecutando el ejemplo de `curl` tal como está escrito

## 4. TTS con la voz clonada

- [x] 4.1 Crear `app/tts_qwen3.py` con la síntesis por partes en el hilo de MLX, el límite de duración y los idiomas `spanish` y `english`; verificar con un modelo falso que el primer audio sale antes de terminar la frase
- [x] 4.2 Implementar la cancelación entre partes; verificar con una prueba que, tras interrumpir, el hilo de MLX queda libre sin sintetizar el resto
- [x] 4.3 Añadir las opciones dinámicas al catálogo, con comprobación, fábrica y calentamiento; verificar con pruebas que una voz nueva aparece sin reiniciar, que los valores por defecto no cambian y que se informa del motivo si falta el modelo, la voz o Apple Silicon
- [x] 4.4 Responder 409 al borrar una voz en uso; verificar con una prueba de API
- [x] 4.5 Verificar con el cliente e2e una sesión en español, otra en inglés y una interrupción con la voz clonada
- [x] 4.6 Generar audio suelto con una voz, que devuelve 409 con una sesión activa; verificar con pruebas y comprobando que la memoria vuelve al nivel anterior tras una generación real

## 5. Módulo «Clonación»

- [x] 5.1 Cambiar la prueba de voz por `POST /voices/{id}/speech`, con textos de hasta 1000 caracteres divididos por frases, y añadir `GET /voices/{id}/reference`; verificar con pruebas de la división, los límites, el 404 y el 409
- [x] 5.2 Crear los dos módulos de la barra lateral, con dirección propia y sin cortar la conversación, y quitar la ventana y el botón «Mis voces»; verificar en el navegador la recarga, el botón de atrás y una sesión activa
- [x] 5.3 Crear «Clonar una voz»: grabación con texto, cronómetro y límite, subida de archivos, consentimiento y errores sin perder lo grabado; verificar en el navegador, también con el micrófono denegado
- [x] 5.4 Crear la biblioteca: escuchar el original, editar, borrar con confirmación y usar en la conversación; verificar cada acción en el navegador
- [x] 5.5 Crear «Generar audio»: texto, voz, idioma, contador, lista de resultados y descarga; verificar con Vitest la lógica y en el navegador un texto de varias frases
- [x] 5.6 Comprobar teclado, modo claro y oscuro, y 390 px de ancho; verificar con capturas
- [x] 5.7 El usuario graba su voz con un micrófono real en Chrome y en Safari; verificar que se crea en los dos y que en Safari también se oye al grabar después de una conversación, sin recargar

## 6. Comprobación conjunta

- [x] 6.1 Medir 5 turnos en español y 5 en inglés con `whisper-small`, y comprobar un STT de MLX, con el pico de memoria; verificar que las medianas y la combinación recomendada quedan en `backend/README.md`. Parakeet en inglés no completó ningún turno: aceptado por el usuario como limitación conocida (29-12-2026)
- [x] 6.2 Crear una voz, generar audio y conversar con la red desconectada de internet; verificar que no hay peticiones fuera de la máquina
- [x] 6.3 Actualizar el README raíz con el uso, la licencia y el aviso de consentimiento; verificar que sus pasos funcionan desde cero
- [x] 6.4 Ejecutar `openspec validate add-voice-cloning --strict`, las pruebas del backend y `npm test` y `npm run build`; verificar que todo pasa

## 7. Eco del agente

- [x] 7.1 Medir en Safari cuánto eco llega al servidor; verificar con niveles por segundo y con la VAD
- [x] 7.2 Crear el filtro de eco y conectarlo a la sesión; verificar con pruebas y con una conversación completa en la que la voz del agente vuelve por el micrófono, con y sin interrupción
- [x] 7.3 Detectar en «Clonación» un micrófono mudo y pedirlo con el tratamiento normal; verificar con Vitest la detección
- [x] 7.4 El usuario conversa en Safari con los altavoces; verificar que el agente ya no se contesta solo

## Workflow follow-up

- Archivar el cambio cuando las tareas estén completas.
- Valorar otro cambio con OpenVoice V2 si se quiere que Piper, Kokoro y Supertonic usen la voz clonada.
