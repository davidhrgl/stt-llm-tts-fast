# Proposal

## Why

Transcribir es lo que más tarda en cada turno: unos 0,9–1 s con Whisper small, el STT por defecto. En una medición aislada en este equipo, Cohere Transcribe 2 Nano, Orukeet y Ribbon 1 transcribieron una frase en 65–109 ms, frente a 719 ms de Whisper small, con menos errores en español. Falta saber cómo se comportan en una conversación completa, con la GPU compartida con el LLM.

## What Changes

- Tres opciones nuevas de STT, en español e inglés:
  - **Cohere Transcribe 2 Nano** (Apache-2.0), con MLX. Se le fija el idioma de la sesión.
  - **Orukeet** (CC-BY-SA-4.0), con MLX. Detecta el idioma por sí mismo.
  - **Ribbon 1** (AGPL-3.0), con ONNX en CPU. Detecta el idioma por sí mismo. No necesita Apple Silicon.
- El nombre visible de las opciones de STT que no permiten fijar el idioma lo indica. Incluye a Parakeet, que ya está en el catálogo: en la medición, Parakeet y Orukeet fallaron las seis veces con un «Sí» suelto (por ejemplo, «See» o «So you»), y Ribbon 1, cinco de seis. Cohere falló dos.
- El catálogo muestra las condiciones de las licencias nuevas (compartir igual en Orukeet; publicar el código en Ribbon 1).
- El script de descarga incluye los tres modelos, con versiones fijadas.
- Se miden sesiones completas con cada opción y se anotan junto a las actuales.

Fuera de alcance:

- Cambiar el STT por defecto: sigue siendo Whisper small. Se decidirá en otro cambio con las mediciones de este.
- La variante «Clean» de Ribbon 1, la versión de 2B de Cohere y los tiempos por palabra.
- Transcripción continua (*streaming*); el banco sigue transcribiendo por segmentos.
- Corregir la confusión de idioma de Parakeet, Orukeet y Ribbon 1.
- Whisper medium.

## Capabilities

### New Capabilities

_Ninguna._

### Modified Capabilities

- `model-catalog`: se añaden las tres opciones de STT, el aviso de las que detectan el idioma por sí mismas y las licencias con condiciones nuevas.

## Impact

- `backend/app/registry.py`: tres entradas en `OPTIONS` y el nombre de Parakeet.
- `backend/app/stt_mlx.py`: servicio de Cohere; Orukeet usa el servicio de Parakeet. La parte común pasa a servir también para Ribbon 1, que tendrá su propio archivo.
- `backend/scripts/download_models.py`: ~2,7 GB más de descarga.
- Dependencias: `mlx-audio` (MIT, solo Apple Silicon; añade `transformers`) y `sherpa-onnx` (Apache-2.0).
- `backend/README.md` y README raíz: modelos, licencias, descarga y mediciones.
- La API y el código de la interfaz no cambian.
