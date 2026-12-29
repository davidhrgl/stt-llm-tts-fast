# Delta: web-console

## ADDED Requirements

### Requirement: Progreso al generar audio

«Generar audio» SHALL indicar el tiempo aproximado antes de generar y, mientras genera, mostrar una barra de progreso con lo que falta. El tiempo MUST presentarse como aproximado, y la barra MUST NOT llegar al final antes de que el audio esté listo.

#### Scenario: Antes de generar

- **WHEN** hay una voz elegida y un texto escrito
- **THEN** se ve cuánto tardará, y cambia con la voz y con el texto

#### Scenario: Durante la generación

- **WHEN** el usuario pulsa generar
- **THEN** la barra avanza y el tiempo restante baja hasta que aparece el audio

#### Scenario: Tarda más de lo previsto

- **WHEN** se supera el tiempo estimado
- **THEN** la barra no se completa y el texto dice que está tardando más

#### Scenario: Falla la generación

- **WHEN** el backend responde con un error
- **THEN** la barra desaparece, se ve el motivo y el fallo no altera las estimaciones
