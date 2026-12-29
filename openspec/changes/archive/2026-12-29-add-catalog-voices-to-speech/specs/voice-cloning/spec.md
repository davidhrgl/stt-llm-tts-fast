# Delta: voice-cloning

## ADDED Requirements

### Requirement: Generar audio con un TTS de serie

El backend SHALL exponer `POST /speech`, que recibe el id de un TTS de serie del catálogo, un texto de hasta 1000 caracteres y un idioma, y responde con el WAV. Con una sesión activa MUST responder 409. MUST NOT sustituir la voz pedida por otra.

#### Scenario: Audio con cada TTS

- **GIVEN** no hay una sesión activa y el modelo está descargado
- **WHEN** un cliente pide un texto en un idioma que la voz habla
- **THEN** recibe un WAV que dice ese texto con esa voz

#### Scenario: Idioma que la voz no habla

- **WHEN** un cliente pide inglés con una voz solo española
- **THEN** el backend responde con un error 4xx que lo explica

#### Scenario: Voz desconocida o sin descargar

- **WHEN** la voz no existe o falta su modelo
- **THEN** el backend responde con un error que dice el motivo y no genera nada

#### Scenario: Sesión activa

- **GIVEN** hay una sesión activa
- **WHEN** un cliente pide generar audio
- **THEN** el backend responde 409 y la conversación no se ve afectada
