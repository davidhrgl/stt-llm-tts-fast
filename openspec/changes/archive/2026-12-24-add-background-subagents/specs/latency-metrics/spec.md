# Spec Delta

## ADDED Requirements

### Requirement: Turnos que delegan
Un turno que crea una tarea SHALL medirse hasta el primer audio del aviso de inicio y MUST indicar que fue delegado. Las medidas que no ocurrieron MUST quedar vacías y no contar en sus medianas.

#### Scenario: Turno delegado
- **WHEN** el usuario pide un análisis y el agente avisa de que empieza
- **THEN** el registro tiene `delegated: true` y un `total_ms` medido hasta ese aviso

### Requirement: Avisos espontáneos sin turno
Cuando el agente cuente el resultado de una tarea sin que el usuario acabe de hablar, el backend MUST NOT registrar un turno ni alterar las medidas de otro.

#### Scenario: Resultado de una tarea
- **GIVEN** la sesión tiene tres turnos registrados
- **WHEN** el agente cuenta el resultado de una tarea
- **THEN** la sesión sigue teniendo tres turnos y las mismas medianas
