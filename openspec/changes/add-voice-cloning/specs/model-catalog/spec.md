# Spec Delta

## ADDED Requirements

### Requirement: Voces clonadas en el catálogo

La categoría `tts` de `GET /models` SHALL incluir una opción por cada voz clonada, con los mismos campos que las demás, un `id` estable y un nombre que indique que es clonada. MUST admitir español e inglés, MUST indicar en `license` que solo se use con voces propias o con permiso, y MUST NOT ser la opción por defecto.

#### Scenario: Voz recién creada

- **GIVEN** se crea una voz llamada «Mi voz»
- **WHEN** un cliente hace `GET /models` sin reiniciar el backend
- **THEN** la lista `tts` incluye esa voz, con `languages` que contiene `es` y `en`
- **AND** los valores por defecto no cambian

#### Scenario: Sin voces

- **GIVEN** no se ha creado ninguna voz
- **WHEN** un cliente hace `GET /models`
- **THEN** la lista `tts` solo contiene los modelos fijos

#### Scenario: Modelo de clonación sin descargar

- **GIVEN** existe una voz y el modelo de clonación no está descargado
- **WHEN** un cliente hace `GET /models`
- **THEN** la voz aparece con `available: false` y un `reason` que indica el comando para descargarlo

#### Scenario: Máquina sin Apple Silicon

- **GIVEN** existe una voz y el backend se ejecuta sin Apple Silicon
- **WHEN** un cliente hace `GET /models`
- **THEN** la voz aparece con `available: false` y un `reason` que nombra Apple Silicon
