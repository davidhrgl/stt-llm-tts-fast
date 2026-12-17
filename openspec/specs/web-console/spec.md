# web-console Specification

## Purpose

Dar al usuario una página web, separada del backend, para elegir el idioma y la combinación de modelos, conversar por voz con el agente y comparar la latencia de cada turno.

## Requirements

### Requirement: Selección de idioma
La interfaz SHALL mostrar un selector de idioma (español o inglés) con el idioma por defecto preseleccionado. Al cambiar el idioma, MUST deshabilitar las opciones de modelos que no lo admiten y preseleccionar los valores por defecto de ese idioma.

#### Scenario: Elegir inglés
- **GIVEN** no hay una sesión activa
- **WHEN** el usuario elige inglés
- **THEN** las opciones que no admiten inglés aparecen deshabilitadas
- **AND** cada selector pasa a la opción por defecto para inglés

### Requirement: Selección de modelos
La interfaz SHALL cargar el catálogo del backend y mostrar un selector por categoría (STT, LLM, TTS), con la opción por defecto preseleccionada y las opciones no disponibles deshabilitadas junto a su motivo.

#### Scenario: Cargar la página
- **WHEN** el usuario abre la interfaz con el backend en marcha
- **THEN** ve el selector de idioma y los tres selectores de modelos con las opciones del catálogo, con español y la opción por defecto de cada uno ya elegidos

#### Scenario: Opción no disponible
- **GIVEN** una opción tiene `available: false`
- **WHEN** el usuario abre su selector
- **THEN** la opción aparece deshabilitada y se muestra su motivo

#### Scenario: Backend apagado
- **WHEN** el usuario abre la interfaz y el backend no responde
- **THEN** la interfaz muestra un mensaje de error claro y no permite iniciar sesión

### Requirement: Iniciar y terminar la conversación
La interfaz SHALL permitir iniciar una sesión con el idioma y la combinación seleccionados (pidiendo acceso al micrófono) y terminarla, y MUST mostrar el estado de la sesión: desconectada, conectando, lista o con error.

#### Scenario: Iniciar conversación
- **WHEN** el usuario pulsa iniciar y concede el micrófono
- **THEN** el estado pasa a conectando y luego a lista, y el usuario puede hablar con el agente

#### Scenario: Micrófono denegado
- **WHEN** el usuario niega el acceso al micrófono
- **THEN** la interfaz muestra el error y no inicia la sesión

#### Scenario: Terminar conversación
- **WHEN** el usuario pulsa terminar
- **THEN** el audio se detiene y el estado vuelve a desconectada

### Requirement: Selección bloqueada durante la sesión
Mientras haya una sesión activa, la interfaz MUST bloquear los selectores de idioma y de modelos y mostrar qué idioma y qué combinación están en uso.

#### Scenario: Sesión activa
- **GIVEN** hay una sesión activa
- **WHEN** el usuario intenta cambiar un selector
- **THEN** el selector no se puede modificar y se indican el idioma y la combinación activos

### Requirement: Transcripción visible
La interfaz SHALL mostrar el texto de cada turno del usuario y de cada respuesta del agente a medida que la conversación avanza.

#### Scenario: Ver la conversación
- **WHEN** el usuario habla y el agente responde
- **THEN** la interfaz muestra el texto transcrito del usuario y el texto de la respuesta del agente

### Requirement: Tabla de latencia por turno
La interfaz SHALL mostrar una fila por turno con cada medida de componente y el total hasta el primer audio, resaltando el total según la meta: dentro de 800 ms o por encima.

#### Scenario: Turno dentro de la meta
- **WHEN** llega un turno con `total_ms` de 650
- **THEN** su fila aparece marcada como dentro de la meta

#### Scenario: Turno fuera de la meta
- **WHEN** llega un turno con `total_ms` de 1200
- **THEN** su fila aparece marcada como fuera de la meta

#### Scenario: Turno incompleto
- **WHEN** llega un turno con `complete: false`
- **THEN** su fila se muestra como incompleta sin total

### Requirement: Resumen de la sesión
La interfaz SHALL mostrar, para la sesión actual, la mediana de cada medida sobre los turnos completos.

#### Scenario: Varios turnos
- **GIVEN** la sesión tiene tres turnos completos
- **WHEN** el usuario mira el resumen
- **THEN** ve la mediana de `stt_ms`, `llm_ttft_ms`, `tts_ttfb_ms` y `total_ms` de esos tres turnos
