# hr-demo-tools Specification

## Purpose

Ofrecer a los subagentes un conjunto de herramientas simuladas de Recursos Humanos, con datos ficticios, para probar la delegación de principio a fin sin sistemas externos.

## Requirements

### Requirement: Consultas de Recursos Humanos
Los subagentes SHALL disponer de estas consultas: plantilla por departamento, ausentismo, rotación con motivos de salida, vacaciones de un empleado, vacantes con candidatos por etapa y costo de nómina por departamento.

#### Scenario: Una consulta
- **WHEN** el usuario pide cuántos empleados hay por departamento
- **THEN** el subagente usa la consulta de plantilla y devuelve la cifra de cada departamento

#### Scenario: Varias consultas en una tarea
- **WHEN** el usuario pide comparar la rotación con el ausentismo
- **THEN** el subagente usa las dos consultas en la misma tarea y el resumen menciona ambas

#### Scenario: Vacaciones de un empleado
- **WHEN** el usuario pregunta cuántos días le quedan a una persona de los datos
- **THEN** el resultado da los días que le quedan, distinguidos de los ya usados

### Requirement: Datos ficticios y estables
Las herramientas MUST usar solo datos ficticios incluidos en el proyecto y devolver lo mismo ante la misma consulta. La nómina MUST darse agregada, sin sueldos individuales. La interfaz MUST identificar los resultados como datos de prueba.

#### Scenario: Repetir una consulta
- **WHEN** se consulta dos veces el ausentismo del mismo periodo
- **THEN** las cifras son iguales

#### Scenario: Sin acceso a internet
- **GIVEN** la máquina no tiene internet
- **WHEN** el usuario pide un análisis de RR. HH.
- **THEN** la tarea termina con normalidad

### Requirement: Trabajo simulado visible
Cada herramienta SHALL tardar un tiempo simulado, de 1 a 4 segundos, para que se aprecie el trabajo en segundo plano.

#### Scenario: Ver el avance
- **WHEN** un subagente llama a una herramienta
- **THEN** su paso aparece en curso durante el tiempo simulado y después como terminado

### Requirement: Datos que no existen
Si se pide un empleado, departamento o periodo que no está en los datos, la herramienta MUST responder que no lo encontró e indicar qué opciones hay, sin inventar valores.

#### Scenario: Empleado desconocido
- **WHEN** el usuario pide las vacaciones de alguien que no está en los datos
- **THEN** el agente dice que no encontró a esa persona y no da ninguna cifra
