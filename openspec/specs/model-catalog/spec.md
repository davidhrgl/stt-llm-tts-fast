# model-catalog Specification

## Purpose

Ofrecer, desde el backend, el catálogo de idiomas y de modelos de STT, LLM y TTS que se pueden combinar en una sesión de voz, para que la interfaz los muestre y el backend valide la combinación elegida sin tocar código.

## Requirements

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

### Requirement: Idiomas de conversación

El catálogo SHALL listar los idiomas de conversación disponibles, español (`es`) e inglés (`en`), con un nombre visible, y MUST marcar el español como idioma por defecto.

#### Scenario: Consultar idiomas

- **WHEN** un cliente hace `GET /models`
- **THEN** `languages` contiene `es` e `en` con su nombre visible
- **AND** `es` aparece marcado como idioma por defecto

### Requirement: Disponibilidad de cada opción

El backend SHALL indicar para cada opción si puede usarse en ese momento y, si no, MUST incluir un motivo legible (por ejemplo, el servidor del LLM no responde o falta descargar el modelo).

#### Scenario: Servidor del LLM detenido

- **GIVEN** el servidor local del LLM no está en ejecución
- **WHEN** un cliente hace `GET /models`
- **THEN** las opciones de LLM aparecen con `available: false` y un `reason` que explica el problema

#### Scenario: Opción lista para usarse

- **GIVEN** los archivos o el servidor de una opción están presentes y responden
- **WHEN** un cliente hace `GET /models`
- **THEN** esa opción aparece con `available: true`

### Requirement: Valores por defecto

El catálogo SHALL indicar, para cada idioma, una opción por defecto en cada categoría que admita ese idioma, para que una sesión pueda iniciarse sin elegir modelos.

#### Scenario: Interfaz sin selección previa

- **WHEN** un cliente consulta `GET /models`
- **THEN** para cada idioma y cada categoría se indica cuál opción es la opción por defecto

#### Scenario: Valor por defecto según el idioma

- **WHEN** un cliente consulta los valores por defecto de `tts` para `en`
- **THEN** la opción indicada admite inglés

### Requirement: Validación de la combinación elegida

El backend SHALL rechazar una combinación que use un idioma o identificador desconocido, una opción no disponible o una opción que no admite el idioma elegido, con un error que diga qué categoría falló y por qué.

#### Scenario: Identificador desconocido

- **WHEN** un cliente pide una sesión con `stt: "no-existe"`
- **THEN** el backend responde con un error 4xx que nombra la categoría `stt` y no inicia ninguna sesión

#### Scenario: Opción no disponible

- **GIVEN** la opción de LLM elegida tiene `available: false`
- **WHEN** un cliente pide una sesión con esa opción
- **THEN** el backend responde con un error 4xx que incluye el motivo de indisponibilidad

#### Scenario: Opción que no admite el idioma

- **GIVEN** la opción de TTS elegida solo admite español
- **WHEN** un cliente pide una sesión con `language: "en"` y esa opción
- **THEN** el backend responde con un error 4xx que nombra la categoría `tts` y el idioma no admitido

#### Scenario: Idioma desconocido

- **WHEN** un cliente pide una sesión con `language: "fr"`
- **THEN** el backend responde con un error 4xx que indica que el idioma no está disponible

### Requirement: Agregar modelos sin cambiar la API

Agregar una opción nueva al catálogo MUST requerir solo registrarla en el backend, sin cambiar la API HTTP ni la interfaz web.

#### Scenario: Nueva opción de TTS

- **GIVEN** se registra una nueva opción de TTS en el backend
- **WHEN** la interfaz vuelve a cargar el catálogo
- **THEN** la nueva opción aparece en la lista de TTS sin cambios en la interfaz

### Requirement: Modelos de STT adicionales

El catálogo SHALL incluir, en la categoría `stt`, las opciones Qwen3-ASR 0.6B, Qwen3-ASR 1.7B, Parakeet TDT 0.6B v3, Cohere Transcribe 2 Nano, Orukeet y Ribbon 1. Cada una MUST admitir español e inglés. Las que permiten fijar el idioma MUST usar el de la sesión; las demás detectan el idioma del audio.

#### Scenario: Opciones de STT nuevas en el catálogo

- **WHEN** un cliente hace `GET /models`
- **THEN** la lista `stt` incluye una opción por cada uno de esos seis modelos, con `languages` que contiene `es` y `en`

#### Scenario: Sesión con un STT nuevo

- **GIVEN** la opción de Parakeet está disponible
- **WHEN** se inicia una sesión en español eligiendo Parakeet como STT
- **THEN** lo que dice el usuario se transcribe en español y el agente responde en español

#### Scenario: Idioma fijado en una frase corta

- **GIVEN** una sesión en español con Cohere Transcribe 2 Nano como STT
- **WHEN** el usuario habla
- **THEN** el modelo recibe el español como idioma, sin detectarlo

#### Scenario: Ribbon 1 sin Apple Silicon

- **GIVEN** el backend se ejecuta en una máquina sin Apple Silicon y Ribbon 1 está descargado
- **WHEN** un cliente hace `GET /models`
- **THEN** Ribbon 1 aparece como disponible
- **AND** Cohere Transcribe 2 Nano y Orukeet aparecen con `available: false` y un `reason` que nombra Apple Silicon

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

El campo `license` de cada opción MUST nombrar la licencia del modelo y, cuando imponga condiciones de uso (atribución, compartir con la misma licencia, publicar el código o restricciones de uso), MUST indicarlo de forma breve.

#### Scenario: Licencia con restricciones de uso

- **WHEN** un cliente hace `GET /models`
- **THEN** la licencia de Supertonic indica OpenRAIL-M y que tiene restricciones de uso
- **AND** la licencia de Parakeet indica CC-BY-4.0 y que requiere atribución

#### Scenario: Licencias que obligan a compartir

- **WHEN** un cliente hace `GET /models`
- **THEN** la licencia de Orukeet indica CC-BY-SA-4.0 y que requiere atribución y compartir igual
- **AND** la licencia de Ribbon 1 indica AGPL-3.0 y que puede obligar a publicar el código

### Requirement: Modelos que admiten tareas
Cada opción de la categoría `llm` SHALL indicar con `supports_tasks` si puede delegar tareas en segundo plano. La opción de LLM por defecto de cada idioma MUST admitirlas. Una sesión con un LLM que no las admite MUST funcionar como conversación normal, sin ofrecer tareas.

#### Scenario: Consultar el catálogo
- **WHEN** un cliente hace `GET /models`
- **THEN** cada opción de `llm` trae `supports_tasks`
- **AND** la opción por defecto para español y para inglés tiene `supports_tasks: true`

#### Scenario: Sesión con un LLM sin tareas
- **GIVEN** la sesión usa un LLM con `supports_tasks: false`
- **WHEN** el usuario pide un análisis de RR. HH.
- **THEN** no se crea ninguna tarea y el agente no dice que esté trabajando en ella

### Requirement: Aviso de detección automática del idioma

El nombre visible de una opción de STT que no permite fijar el idioma de la sesión MUST indicar que detecta el idioma, para que se tenga en cuenta al elegirla.

#### Scenario: Opciones que detectan el idioma

- **WHEN** un cliente hace `GET /models`
- **THEN** los nombres de Parakeet, Orukeet y Ribbon 1 indican que detectan el idioma
- **AND** los de Whisper, Qwen3-ASR y Cohere Transcribe 2 Nano no lo indican

### Requirement: Voces clonadas en el catálogo

La categoría `tts` de `GET /models` SHALL incluir una opción por cada voz clonada, con los mismos campos que las demás, un `id` estable y un nombre que indique que es clonada. MUST admitir español e inglés, MUST indicar en `license` que solo se use con voces propias o con permiso, y MUST NOT ser la opción por defecto.

#### Scenario: Voz recién creada

- **GIVEN** se crea una voz llamada «Mi voz»
- **WHEN** un cliente hace `GET /models` sin reiniciar el backend
- **THEN** la lista `tts` incluye esa voz, con `languages` que contiene `es` y `en`
- **AND** los valores por defecto no cambian

#### Scenario: Sin voces

- **GIVEN** no se ha creado ninguna voz
- **WHEN** un cliente hace `GET /models`
- **THEN** la lista `tts` solo contiene los modelos fijos

#### Scenario: Modelo de clonación sin descargar

- **GIVEN** existe una voz y el modelo de clonación no está descargado
- **WHEN** un cliente hace `GET /models`
- **THEN** la voz aparece con `available: false` y un `reason` que indica el comando para descargarlo

#### Scenario: Máquina sin Apple Silicon

- **GIVEN** existe una voz y el backend se ejecuta sin Apple Silicon
- **WHEN** un cliente hace `GET /models`
- **THEN** la voz aparece con `available: false` y un `reason` que nombra Apple Silicon

### Requirement: Modelos de clonación en el catálogo

`GET /models` SHALL incluir, en la clave `cloning`, los modelos que pueden clonar voces. Cada uno MUST traer `id`, `name`, `license`, `languages`, `available`, `reason` y si es el modelo por defecto. Exactamente uno MUST ser el modelo por defecto.

#### Scenario: Un solo modelo

- **WHEN** un cliente hace `GET /models`
- **THEN** `cloning` contiene Qwen3-TTS 0.6B con su licencia, marcado como modelo por defecto

#### Scenario: Modelo sin descargar

- **GIVEN** el modelo de clonación no está descargado
- **WHEN** un cliente hace `GET /models`
- **THEN** aparece con `available: false` y un `reason` que incluye el comando para descargarlo

#### Scenario: Registrar otro modelo

- **GIVEN** se registra un segundo modelo de clonación en el backend
- **WHEN** la interfaz vuelve a cargar el catálogo
- **THEN** el modelo aparece en el selector de clonación sin cambios en la interfaz
