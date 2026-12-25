# chart-generation Specification

## Purpose

Convertir los datos consultados por un subagente en una imagen estadística, entregarla a la interfaz y dar al agente una interpretación que pueda explicar en voz.

## Requirements

### Requirement: Creación de gráficos
Un subagente SHALL poder crear un gráfico como imagen PNG a partir de los datos que consultó en la misma tarea. MUST usar barras para comparar categorías y líneas para una evolución en el tiempo, con título, unidades y valores legibles.

#### Scenario: Comparar departamentos
- **WHEN** el usuario pide un gráfico del ausentismo por departamento
- **THEN** la tarea produce un gráfico de barras con un valor por departamento

#### Scenario: Evolución en el tiempo
- **WHEN** el usuario pide un gráfico de la rotación por mes
- **THEN** la tarea produce un gráfico de líneas con los meses en orden

#### Scenario: Gráfico sin datos previos
- **WHEN** un subagente pide un gráfico sin haber consultado datos
- **THEN** no se crea ninguna imagen y el subagente recibe el motivo

### Requirement: Entrega de la imagen
El backend SHALL ofrecer cada gráfico en `GET /charts/{id}.png` y enviar a la interfaz su dirección, título, texto alternativo e interpretación. Los gráficos MUST seguir disponibles hasta que empiece otra sesión.

#### Scenario: Recibir un gráfico
- **WHEN** termina una tarea que creó un gráfico
- **THEN** la interfaz recibe su dirección y esa dirección devuelve la imagen PNG

#### Scenario: Gráfico inexistente
- **WHEN** se pide un identificador que no existe
- **THEN** el backend responde 404

### Requirement: Interpretación del gráfico
Cada gráfico SHALL incluir una interpretación en el idioma de la sesión, calculada con los mismos datos que se dibujaron: valor más alto, valor más bajo y, en series de tiempo, tendencia. El agente MUST usarla al explicar el gráfico en voz.

#### Scenario: Explicar el gráfico
- **GIVEN** un gráfico de ausentismo con el máximo en Operaciones y el mínimo en TI
- **WHEN** el agente cuenta el resultado
- **THEN** menciona que hay un gráfico y que Operaciones tiene el valor más alto

#### Scenario: Preguntar por el gráfico
- **GIVEN** el agente ya presentó un gráfico
- **WHEN** el usuario pregunta cuál es el valor más bajo
- **THEN** el agente responde con el valor dibujado
