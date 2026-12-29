# Delta: voice-cloning

## ADDED Requirements

### Requirement: Crear una voz con varios audios

`POST /voices` SHALL aceptar varios audios, cada uno con su transcripción opcional, y crear una sola voz con todos en el orden recibido. Cada audio MUST cumplir la validación del fragmento, y entre todos MUST NOT superar 50 segundos. La voz SHALL indicar en `clips` cuántos audios la forman.

#### Scenario: Dos audios

- **WHEN** un cliente envía dos audios válidos de 20 segundos con sus transcripciones
- **THEN** se crea una voz cuyo fragmento y cuya transcripción contienen los dos, en orden

#### Scenario: Un audio no sirve

- **WHEN** el segundo de tres audios dura 3 segundos
- **THEN** el backend responde con un error 4xx que dice cuál es y por qué, y no guarda nada

#### Scenario: Demasiado audio

- **WHEN** los audios suman más de 50 segundos
- **THEN** el backend responde con un error 4xx que indica el máximo

#### Scenario: Falta una transcripción

- **WHEN** solo uno de los audios llega sin transcripción
- **THEN** se transcribe ese y se respeta el texto de los demás
