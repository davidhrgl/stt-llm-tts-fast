# Spec Delta

## ADDED Requirements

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
