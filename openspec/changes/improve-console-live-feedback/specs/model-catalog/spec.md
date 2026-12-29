# Spec Delta

## ADDED Requirements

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
