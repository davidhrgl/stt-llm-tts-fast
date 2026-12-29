# Spec Delta

## ADDED Requirements

### Requirement: Transcripción parcial mientras el usuario habla

Con un STT que admite transcripción parcial, el backend SHALL enviar al cliente, mientras el usuario habla, el texto reconocido hasta ese momento, marcado como provisional. Cada texto provisional MUST sustituir al anterior de la misma intervención. Tras el fin de voz MUST enviarse solo la transcripción definitiva.

#### Scenario: Frase larga

- **GIVEN** una sesión con un STT que admite transcripción parcial
- **WHEN** el usuario habla durante 6 segundos seguidos
- **THEN** el cliente recibe varios textos provisionales antes de que termine y, después, uno definitivo

#### Scenario: Provisional atrasado

- **GIVEN** se está calculando un texto provisional
- **WHEN** el usuario deja de hablar
- **THEN** ese texto se descarta y el siguiente que recibe el cliente es el definitivo

#### Scenario: STT sin transcripción parcial

- **GIVEN** una sesión con Whisper como STT
- **WHEN** el usuario habla
- **THEN** el cliente recibe solo la transcripción definitiva y la conversación funciona como hasta ahora

#### Scenario: Voz clonada en el mismo procesador

- **GIVEN** una sesión con una voz clonada y un STT que comparte con ella la GPU
- **WHEN** el usuario habla
- **THEN** no se calculan textos provisionales

### Requirement: Los textos provisionales no alteran la conversación

Los textos provisionales MUST NOT iniciar ni cerrar turnos, llegar al LLM, interrumpir al agente ni contar en las métricas. Si falla uno, la transcripción definitiva MUST llegar igualmente.

#### Scenario: El LLM solo recibe el texto definitivo

- **WHEN** un turno genera tres textos provisionales y uno definitivo
- **THEN** el mensaje del usuario que recibe el LLM contiene solo el texto definitivo

#### Scenario: Métricas

- **WHEN** termina un turno con textos provisionales
- **THEN** `stt_ms` mide hasta la transcripción definitiva

#### Scenario: Falla un provisional

- **WHEN** falla el cálculo de un texto provisional
- **THEN** la sesión sigue y el turno se transcribe y se responde con normalidad
