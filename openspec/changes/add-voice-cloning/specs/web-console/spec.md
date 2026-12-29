# Spec Delta

## ADDED Requirements

### Requirement: Módulos en la barra lateral

La barra lateral SHALL mostrar dos módulos independientes, «Voz» y «Clonación», y marcar el que está abierto. Cada uno MUST tener su propia dirección. Cambiar de módulo MUST NOT cortar una conversación en curso.

#### Scenario: Abrir el módulo

- **WHEN** el usuario pulsa «Clonación» en la barra lateral
- **THEN** ve solo el módulo de clonación, sin los paneles de la conversación, y la barra lateral lo marca como actual

#### Scenario: Recargar y volver atrás

- **GIVEN** el usuario está en «Clonación»
- **WHEN** recarga la página
- **THEN** sigue en «Clonación», y el botón de atrás del navegador vuelve al módulo anterior

#### Scenario: Conversación en curso

- **GIVEN** hay una sesión activa en «Voz»
- **WHEN** el usuario abre «Clonación»
- **THEN** la conversación sigue, la cabecera muestra su estado, y generar audio aparece deshabilitado con el motivo

#### Scenario: Teclado y móvil

- **WHEN** el usuario usa el módulo con el teclado o en una pantalla de 390 px
- **THEN** puede usar todos sus controles y la página no se desplaza en horizontal

### Requirement: Clonar una voz desde el módulo

El módulo SHALL permitir grabar un fragmento con el micrófono o subir un archivo. Para grabar MUST mostrar un texto que leer, el tiempo transcurrido y el límite de 30 segundos, y MUST permitir escuchar el resultado y repetirlo. SHALL pedir un nombre y la confirmación de que la voz es propia o se tiene permiso, y MUST NOT permitir crearla sin ambos.

#### Scenario: Grabar leyendo el texto

- **WHEN** el usuario graba el texto propuesto y detiene la grabación
- **THEN** puede escucharla y el texto propuesto queda como transcripción, que se puede editar

#### Scenario: Límite de tiempo

- **WHEN** la grabación llega a 30 segundos
- **THEN** se detiene sola y conserva lo grabado

#### Scenario: Subir un archivo

- **WHEN** el usuario sube un audio y deja vacía la transcripción
- **THEN** la voz se crea y se abre la transcripción obtenida para que pueda corregirla

#### Scenario: Micrófono denegado

- **WHEN** el usuario niega el acceso al micrófono
- **THEN** el módulo lo explica y sigue permitiendo subir un archivo

#### Scenario: Falta la confirmación

- **WHEN** el usuario no ha marcado la confirmación
- **THEN** el botón de crear está deshabilitado

#### Scenario: Fragmento rechazado

- **WHEN** el backend rechaza el fragmento por tener poco volumen
- **THEN** el módulo muestra ese motivo y conserva el nombre, el texto y la grabación

### Requirement: Biblioteca de voces

El módulo SHALL listar las voces creadas y permitir, en cada una, escuchar el fragmento original, editar su nombre y su transcripción, borrarla y usarla en la conversación. Antes de borrar MUST pedir confirmación.

#### Scenario: Sin voces

- **GIVEN** no se ha creado ninguna voz
- **WHEN** el usuario abre el módulo
- **THEN** la biblioteca explica que está vacía y cómo crear la primera

#### Scenario: Voz creada

- **WHEN** el usuario crea una voz
- **THEN** aparece en la biblioteca y queda elegida para generar audio, sin recargar la página

#### Scenario: Usar en la conversación

- **WHEN** el usuario pulsa «Usar en conversación» sin una sesión activa
- **THEN** se abre «Voz» con esa voz elegida como TTS

#### Scenario: Borrar una voz elegida

- **GIVEN** la voz está elegida como TTS en «Voz»
- **WHEN** el usuario la borra y lo confirma
- **THEN** desaparece de la biblioteca y el selector vuelve a la opción por defecto del idioma

### Requirement: Generar audio desde el módulo

El módulo SHALL permitir escribir un texto, elegir una voz y un idioma, y generar el audio. MUST mostrar los caracteres usados y el máximo, e indicar que se está generando. Los audios generados MUST poder escucharse, descargarse y quitarse, y se conservan mientras la página está abierta.

#### Scenario: Generar y descargar

- **GIVEN** existe una voz y no hay una sesión activa
- **WHEN** el usuario escribe un texto y pulsa generar
- **THEN** el módulo indica que está trabajando y después suena el audio, que queda el primero de la lista y se puede descargar como WAV

#### Scenario: Sin voces o sin texto

- **WHEN** no hay ninguna voz o el texto está vacío
- **THEN** el botón de generar está deshabilitado y se dice qué falta

#### Scenario: Modelo sin descargar

- **GIVEN** existe una voz y el modelo de clonación no está descargado
- **WHEN** el usuario abre el módulo
- **THEN** ve el motivo y el comando para descargarlo
