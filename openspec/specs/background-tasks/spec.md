# background-tasks Specification

## Purpose

Permitir que el agente de voz encargue trabajos a subagentes en segundo plano, siga conversando mientras trabajan y cuente cada resultado sin interrumpir al usuario.

## Requirements

### Requirement: Delegación por decisión del agente
Cuando una petición del usuario requiera consultar o analizar datos, el agente SHALL crear un subagente nuevo para esa petición. Cuando pueda contestar con la conversación, MUST responder directamente sin crear ninguno.

#### Scenario: Petición que necesita trabajo
- **GIVEN** una sesión activa con un LLM que admite tareas
- **WHEN** el usuario pide «analiza el ausentismo por departamento»
- **THEN** se crea una tarea nueva con un título que describe la petición

#### Scenario: Petición que no necesita trabajo
- **WHEN** el usuario saluda o hace una pregunta general
- **THEN** el agente responde y no se crea ninguna tarea

#### Scenario: Pregunta sobre un resultado ya entregado
- **GIVEN** el agente ya contó el ausentismo de todos los departamentos
- **WHEN** el usuario pregunta cuál era el más alto
- **THEN** el agente responde con ese resultado, sin crear otra tarea

### Requirement: Aviso de inicio en voz
Al crear una tarea, el agente SHALL decir en voz, en el idioma de la sesión, que empieza a trabajar en ella y que avisará al terminar.

#### Scenario: Tarea aceptada
- **WHEN** se crea una tarea
- **THEN** el usuario oye un aviso breve que nombra la tarea
- **AND** el aviso aparece también en la conversación

### Requirement: Conversación sin bloqueo
Mientras haya tareas en curso, el agente MUST seguir escuchando y respondiendo. Una interrupción del usuario MUST NOT detener ninguna tarea.

#### Scenario: Otra pregunta durante una tarea
- **GIVEN** hay una tarea en curso
- **WHEN** el usuario hace una pregunta general
- **THEN** el agente la responde antes de que la tarea termine

#### Scenario: Interrumpir al agente
- **GIVEN** hay una tarea en curso y el agente está hablando
- **WHEN** el usuario lo interrumpe
- **THEN** el agente se calla y la tarea continúa

### Requirement: Varias tareas a la vez
El sistema SHALL permitir hasta tres tareas en curso, cada una con su propio subagente y sin mezclar sus datos. Por encima de ese límite, el agente MUST decir que hay que esperar y no crear la tarea.

#### Scenario: Segunda tarea durante la primera
- **GIVEN** hay una tarea de ausentismo en curso
- **WHEN** el usuario pide además las vacantes abiertas
- **THEN** hay dos tareas en curso y cada una termina con su propio resultado

#### Scenario: Límite alcanzado
- **GIVEN** hay tres tareas en curso
- **WHEN** el usuario pide otra
- **THEN** el agente dice que debe terminar alguna antes y no se crea la cuarta

### Requirement: Estado y pasos de cada tarea
El backend SHALL enviar a la interfaz cada cambio de una tarea, con su identificador, título, estado y pasos. Los estados son: en cola, trabajando, lista, presentada y con error. Cada paso MUST indicar qué se hace y cuánto tardó.

#### Scenario: Seguir una tarea
- **WHEN** un subagente consulta el ausentismo, lo analiza y crea un gráfico
- **THEN** la interfaz recibe esos tres pasos en orden, cada uno al empezar y al terminar

### Requirement: Resultado sin interrumpir
Cuando una tarea termine, el agente MUST esperar para contarla a que el usuario no esté hablando, el agente no esté hablando y no haya una respuesta pendiente.

#### Scenario: Termina mientras el usuario habla
- **GIVEN** el usuario está hablando
- **WHEN** termina una tarea
- **THEN** el agente no habla y la tarea queda como lista
- **AND** el agente responde primero a lo que dijo el usuario y después cuenta el resultado

#### Scenario: Termina en silencio
- **GIVEN** nadie está hablando ni hay respuesta pendiente
- **WHEN** termina una tarea
- **THEN** el agente cuenta el resultado sin que el usuario pregunte y la tarea pasa a presentada

#### Scenario: El usuario se adelanta
- **GIVEN** el agente va a contar un resultado y todavía no ha sonado
- **WHEN** el usuario empieza a hablar
- **THEN** el resultado vuelve a esperar y se cuenta en la siguiente oportunidad

#### Scenario: Terminan dos seguidas
- **WHEN** dos tareas terminan mientras el agente habla
- **THEN** el agente las cuenta de una en una, en el orden en que terminaron

### Requirement: Contenido del resultado
El agente SHALL contar en voz un resumen breve de lo que se hizo y del hallazgo principal, en el idioma de la sesión. Las cifras del resumen MUST proceder de las herramientas usadas en esa tarea.

#### Scenario: Resumen con cifras
- **GIVEN** la herramienta devolvió un ausentismo de 5,4 % en Operaciones
- **WHEN** el agente cuenta el resultado
- **THEN** la cifra que dice para Operaciones es 5,4 %

#### Scenario: El subagente escribe una cifra ajena
- **WHEN** el resumen de un subagente contiene una cifra que ninguna herramienta devolvió
- **THEN** ese resumen se descarta y se usa uno compuesto con los datos de las herramientas

### Requirement: Fallo de una tarea
Si un subagente falla o supera 60 segundos, la tarea SHALL quedar con error y el agente MUST decirlo en la siguiente oportunidad, sin inventar un resultado. Las demás tareas y la conversación MUST continuar.

#### Scenario: Falla una herramienta
- **GIVEN** hay dos tareas en curso
- **WHEN** una falla
- **THEN** la interfaz la muestra con error y su motivo, el agente avisa en voz y la otra termina con normalidad

### Requirement: Cierre con tareas en curso
Al terminar la sesión, el backend MUST detener sus tareas y liberar sus recursos. Una sesión nueva MUST empezar sin tareas de la anterior.

#### Scenario: Terminar durante una tarea
- **GIVEN** hay una tarea en curso
- **WHEN** el usuario termina la sesión e inicia otra
- **THEN** la sesión nueva no muestra ni cuenta la tarea anterior
