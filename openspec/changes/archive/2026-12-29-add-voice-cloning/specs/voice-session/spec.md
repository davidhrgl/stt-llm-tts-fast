# Spec Delta

## ADDED Requirements

### Requirement: El agente no se escucha a sí mismo

Mientras el agente habla, el backend SHALL comparar el audio del micrófono con el que está enviando y descartar el que sea su propia voz, aunque el navegador no cancele el eco. MUST NOT descartar la voz del usuario por parecerse a la del agente, como ocurre con una voz clonada. Con el agente callado, MUST NOT retrasar ni cambiar el audio del micrófono.

#### Scenario: Eco por los altavoces

- **GIVEN** el agente está hablando y su voz vuelve por el micrófono
- **WHEN** el usuario no dice nada
- **THEN** el agente termina su respuesta y no aparece ningún turno del usuario

#### Scenario: Interrupción con eco

- **GIVEN** el agente está hablando y su voz vuelve por el micrófono
- **WHEN** el usuario habla, aunque el agente use su voz clonada
- **THEN** el audio del agente se detiene y el nuevo turno se procesa
