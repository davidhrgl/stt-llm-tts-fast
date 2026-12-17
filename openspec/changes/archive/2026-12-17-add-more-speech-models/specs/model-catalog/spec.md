# Spec Delta

## MODIFIED Requirements

### Requirement: Listado de opciones por categoría

El backend SHALL exponer `GET /models`, que responde con las opciones de las categorías `stt`, `llm` y `tts`. Cada opción MUST incluir un identificador estable, un nombre visible, la licencia del modelo, los idiomas que admite y si está disponible en la máquina.

#### Scenario: Consultar el catálogo

- **WHEN** un cliente hace `GET /models`
- **THEN** recibe un 200 con un objeto que tiene las claves `languages`, `stt`, `llm` y `tts`
- **AND** cada opción trae `id`, `name`, `license`, `languages` y `available`

#### Scenario: Catálogo inicial

- **WHEN** el backend arranca con la configuración por defecto
- **THEN** para cada idioma de conversación (español e inglés), cada categoría tiene al menos una opción que funciona en CPU y admite ese idioma
- **AND** los valores por defecto de cada idioma son opciones que funcionan en CPU

## ADDED Requirements

### Requirement: Modelos de STT adicionales

El catálogo SHALL incluir, en la categoría `stt`, las opciones Qwen3-ASR 0.6B, Qwen3-ASR 1.7B y Parakeet TDT 0.6B v3. Cada una MUST admitir español e inglés y transcribir en el idioma de la sesión.

#### Scenario: Opciones de STT nuevas en el catálogo

- **WHEN** un cliente hace `GET /models`
- **THEN** la lista `stt` incluye una opción por cada uno de esos tres modelos, con `languages` que contiene `es` y `en`

#### Scenario: Sesión con un STT nuevo

- **GIVEN** la opción de Parakeet está disponible
- **WHEN** se inicia una sesión en español eligiendo Parakeet como STT
- **THEN** lo que dice el usuario se transcribe en español y el agente responde en español

### Requirement: Modelos de TTS adicionales

El catálogo SHALL incluir, en la categoría `tts`, las opciones Kokoro y Supertonic. Cada una MUST admitir español e inglés y hablar con una voz del idioma de la sesión.

#### Scenario: Opciones de TTS nuevas en el catálogo

- **WHEN** un cliente hace `GET /models`
- **THEN** la lista `tts` incluye Kokoro y Supertonic, con `languages` que contiene `es` y `en`

#### Scenario: Misma opción, idioma distinto

- **GIVEN** la opción Kokoro está disponible
- **WHEN** se inicia una sesión en inglés con Kokoro y después otra en español con Kokoro
- **THEN** la primera responde con una voz en inglés y la segunda con una voz en español

### Requirement: Modelos descargados antes de usarse

Una opción cuyo modelo no está en disco MUST aparecer como no disponible, con un motivo que indique cómo descargarlo. Iniciar una sesión MUST NOT descargar modelos ni consultar servicios externos.

#### Scenario: Modelo sin descargar

- **GIVEN** los pesos de Supertonic no están descargados
- **WHEN** un cliente hace `GET /models`
- **THEN** Supertonic aparece con `available: false` y un `reason` que indica el comando para descargarlo

#### Scenario: Sesión sin acceso a internet

- **GIVEN** los modelos de una combinación nueva están descargados
- **WHEN** se inicia una sesión con esa combinación y la máquina no tiene salida a internet
- **THEN** la sesión carga los modelos y queda lista igual que con acceso a internet

### Requirement: Opciones que dependen del hardware

Una opción que solo funciona en cierto hardware MUST aparecer como no disponible en una máquina que no lo tiene, con un motivo que nombre el requisito. El resto del catálogo MUST seguir funcionando.

#### Scenario: Máquina sin Apple Silicon

- **GIVEN** el backend se ejecuta en una máquina sin Apple Silicon
- **WHEN** un cliente hace `GET /models`
- **THEN** las opciones de STT que requieren Apple Silicon aparecen con `available: false` y un `reason` que lo dice
- **AND** las opciones por defecto siguen disponibles

### Requirement: Licencias con condiciones

El campo `license` de cada opción MUST nombrar la licencia del modelo y, cuando imponga condiciones de uso (atribución o restricciones de uso), MUST indicarlo de forma breve.

#### Scenario: Licencia con restricciones de uso

- **WHEN** un cliente hace `GET /models`
- **THEN** la licencia de Supertonic indica OpenRAIL-M y que tiene restricciones de uso
- **AND** la licencia de Parakeet indica CC-BY-4.0 y que requiere atribución
