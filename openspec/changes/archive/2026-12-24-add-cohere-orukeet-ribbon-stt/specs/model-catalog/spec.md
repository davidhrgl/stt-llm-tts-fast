# Spec Delta

## ADDED Requirements

### Requirement: Aviso de detección automática del idioma

El nombre visible de una opción de STT que no permite fijar el idioma de la sesión MUST indicar que detecta el idioma, para que se tenga en cuenta al elegirla.

#### Scenario: Opciones que detectan el idioma

- **WHEN** un cliente hace `GET /models`
- **THEN** los nombres de Parakeet, Orukeet y Ribbon 1 indican que detectan el idioma
- **AND** los de Whisper, Qwen3-ASR y Cohere Transcribe 2 Nano no lo indican

## MODIFIED Requirements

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
