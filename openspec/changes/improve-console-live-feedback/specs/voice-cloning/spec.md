# Spec Delta

## ADDED Requirements

### Requirement: Modelo de clonación de cada voz

Cada voz SHALL guardar el modelo que la clona. Si no se indica al crearla, MUST ser el modelo por defecto. `PATCH /voices/{id}` SHALL permitir cambiarlo sin volver a grabar. Ese modelo MUST usarse al generar audio y al conversar con la voz.

#### Scenario: Crear sin indicar modelo

- **WHEN** un cliente crea una voz sin indicar el modelo
- **THEN** la respuesta trae en `model` el modelo por defecto

#### Scenario: Voz anterior a este cambio

- **GIVEN** existe una voz guardada sin modelo
- **WHEN** un cliente hace `GET /voices`
- **THEN** la voz aparece con el modelo por defecto y se puede usar sin volver a crearla

#### Scenario: Modelo desconocido

- **WHEN** un cliente crea o corrige una voz con un modelo que no existe
- **THEN** el backend responde con un error 4xx que lo indica y no guarda nada

#### Scenario: El modelo de la voz ya no está en el catálogo

- **GIVEN** una voz usa un modelo que se retiró del catálogo
- **WHEN** un cliente pide generar audio con ella
- **THEN** el backend responde con un error que pide elegir otro modelo, sin usar uno distinto por su cuenta

## MODIFIED Requirements

### Requirement: Crear una voz a partir de un fragmento

El backend SHALL exponer `POST /voices`, que recibe un nombre, un fragmento de audio, la confirmación de consentimiento y, de forma opcional, su transcripción y el modelo de clonación. Responde con la voz creada: `id`, `name`, `transcript`, `duration_seconds`, `created_at` y `model`. La voz MUST seguir existiendo tras reiniciar el backend.

#### Scenario: Voz creada

- **WHEN** un cliente envía un nombre, un fragmento válido de 12 segundos, su transcripción y el consentimiento
- **THEN** el backend responde 201 con la voz y su `id`
- **AND** `GET /voices` la incluye

#### Scenario: Reinicio del backend

- **GIVEN** existe una voz creada
- **WHEN** el backend se reinicia
- **THEN** `GET /voices` la sigue incluyendo

#### Scenario: Audio grabado en el navegador

- **WHEN** el fragmento llega en el formato con el que graba el navegador (WebM o MP4) o como WAV, MP3 o M4A
- **THEN** la voz se crea igual
