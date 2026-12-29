# Design

## Decisions

- **Dirección aparte, `POST /speech`.** `/voices/{id}` son recursos del usuario; un TTS de serie no lo es. Las voces clonadas conservan la suya, así que nada deja de funcionar.
- **Reutilizar las fábricas del catálogo.** Cada TTS de serie declara `speak`, que usa el modelo que su servicio ya sabe cargar. No se monta un pipeline y la voz es la misma que en la conversación.
- **Cargar y soltar en cada petición.** Son modelos ONNX pequeños que cargan en torno a un segundo; no se queda memoria ocupada.
- **Trozos de hasta 200 caracteres para Supertonic.** Falla con unas 1000 letras seguidas sin puntuación; se usa el mismo corte que con las voces clonadas.
- **También 409 con una sesión activa.** Corren en CPU y restarían velocidad a la conversación.
- **La interfaz limita los idiomas a los de la voz.** Piper habla uno por voz; el backend lo valida igual.
