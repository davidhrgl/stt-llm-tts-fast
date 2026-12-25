# Tasks

## 1. Dependencias y descarga

- [x] 1.1 Añadir `mlx-audio` (con marcador de Apple Silicon) y `sherpa-onnx` a `backend/pyproject.toml`; verificar que `uv sync` termina, que las pruebas actuales pasan y que Qwen3-ASR y Parakeet siguen transcribiendo un audio de prueba
- [x] 1.2 Añadir los tres modelos a `scripts/download_models.py` con las revisiones de `design.md` y el SHA-256 de Ribbon 1; verificar con `--only` que quedan en disco y, con una prueba, que un archivo con otro SHA-256 se rechaza sin extraerlo
- [x] 1.3 Verificar que los tres se cargan y transcriben desde disco con `HF_HUB_OFFLINE=1`

## 2. Servicios de STT

- [x] 2.1 Separar de `app/stt_mlx.py` la base común por segmentos; verificar que las pruebas actuales de `test_stt_mlx.py` pasan
- [x] 2.2 Crear el servicio de Cohere con el idioma de la sesión; verificar con una prueba que el modelo recibe `es` o `en`, y con un audio en cada idioma
- [x] 2.3 Generalizar la fábrica de Parakeet para usar también Orukeet; verificar con un audio en cada idioma y cada modelo
- [x] 2.4 Crear el servicio de Ribbon 1 con `sherpa-onnx` en su propio hilo; verificar con un audio en cada idioma y con un segmento vacío

## 3. Catálogo

- [x] 3.1 Registrar `cohere-nano`, `orukeet` y `ribbon-1` con nombre, licencia con condiciones, idiomas, comprobación y calentamiento, sin `default_for`; verificar con pruebas de `GET /models` que aparecen y que los valores por defecto no cambian
- [x] 3.2 Indicar en los nombres de Parakeet, Orukeet y Ribbon 1 que detectan el idioma; verificar con una prueba que los demás STT no lo indican
- [x] 3.3 Comprobar la disponibilidad; verificar con pruebas de modelo sin descargar, revisión distinta de la fijada y máquina sin Apple Silicon (Ribbon 1 disponible, los otros dos no)

## 4. Sesiones y mediciones

- [x] 4.1 Hacer con cada modelo una sesión de cinco turnos en español y otra en inglés con Qwen3 4B y Piper; verificar que todos los turnos se completan y anotar las medianas en `backend/README.md`, junto a una referencia de Whisper small medida igual
- [x] 4.2 Comprobar en una sesión con cada modelo una interrupción y una respuesta corta («Sí»); anotar el resultado
- [x] 4.3 Medir la memoria con Orukeet y Qwen3 4B, y comprobar que se libera al cerrar la sesión; anotarlo en `backend/README.md`
- [x] 4.4 Elegir los tres en la interfaz; verificar que el nombre completo se lee a 390 y 1440 px y que la sesión se inicia

## 5. Documentación y cierre

- [x] 5.1 Actualizar `backend/README.md` y el README raíz: modelos, tamaño de descarga, licencias de pesos y paquetes, y avisos de Ribbon 1 y de detección de idioma; verificar que coinciden con el catálogo
- [x] 5.2 Ejecutar las pruebas del backend, `npm test`, `npm run build` y `openspec validate add-cohere-orukeet-ribbon-stt --strict`; verificar que todo pasa
