# Spec Delta

## Purpose

Ofrecer, desde el backend, el catálogo de idiomas y de modelos de STT, LLM y TTS que se pueden combinar en una sesión de voz, para que la interfaz los muestre y el backend valide la combinación elegida sin tocar código.

## ADDED Requirements

### Requirement: Listado de opciones por categoría

El backend SHALL exponer `GET /models`, que responde con las opciones de las categorías `stt`, `llm` y `tts`. Cada opción MUST incluir un identificador estable, un nombre visible, la licencia del modelo, los idiomas que admite y si está disponible en la máquina.

#### Scenario: Consultar el catálogo

- **WHEN** un cliente hace `GET /models`
- **THEN** recibe un 200 con un objeto que tiene las claves `languages`, `stt`, `llm` y `tts`
- **AND** cada opción trae `id`, `name`, `license`, `languages` y `available`

#### Scenario: Catálogo inicial

- **WHEN** el backend arranca con la configuración por defecto
- **THEN** para cada idioma de conversación (español e inglés), cada categoría tiene al menos una opción que funciona en CPU y admite ese idioma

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
