# Spec Delta

## ADDED Requirements

### Requirement: Dictado accesible
El dictado MUST NOT leerse letra a letra en los lectores de pantalla: cada mensaje SHALL anunciarse una sola vez, al completarse. Con movimiento reducido, el texto MUST aparecer sin animación. Si el usuario se desplaza hacia arriba para releer, los mensajes nuevos MUST NOT moverlo de sitio.

#### Scenario: Lector de pantalla
- **WHEN** el agente termina de decir una respuesta
- **THEN** el lector de pantalla la anuncia una vez, completa

#### Scenario: Movimiento reducido
- **GIVEN** el sistema pide reducir el movimiento
- **WHEN** llega texto nuevo
- **THEN** aparece por frases completas, sin efecto de escritura

#### Scenario: Releer durante la conversación
- **GIVEN** el usuario se desplazó hacia arriba en la conversación
- **WHEN** el agente sigue hablando
- **THEN** la conversación no salta al final hasta que el usuario vuelve abajo

### Requirement: Gráfico de latencia por turno
La interfaz SHALL mostrar, junto a la tabla, una gráfica por medida: fin de turno, STT, primer token, primer audio y total. Cada turno MUST añadirse a las cinco en cuanto llega, sin recargar ni reiniciar lo dibujado. Se muestran los últimos 20 turnos; la tabla los conserva todos.

#### Scenario: Llega un turno
- **GIVEN** la sesión tiene tres turnos
- **WHEN** llega el cuarto
- **THEN** cada gráfica añade su valor a la derecha y muestra la cifra del último turno

#### Scenario: Sin turnos
- **WHEN** la sesión aún no tiene turnos
- **THEN** las gráficas muestran su línea objetivo y un texto que explica que se llenarán al conversar

#### Scenario: Medida que no ocurrió
- **WHEN** llega un turno incompleto o delegado al que le falta una medida
- **THEN** esa gráfica deja un hueco en ese turno, sin dibujar un cero

#### Scenario: Turno muy lento
- **WHEN** un turno tarda mucho más que el objetivo
- **THEN** la escala se ajusta para que quepa y la línea objetivo sigue visible

#### Scenario: Consultar un turno
- **WHEN** el usuario pasa el puntero por un turno o llega a él con el teclado
- **THEN** ve el número de turno, el valor y la diferencia con el objetivo

#### Scenario: Sesión nueva
- **WHEN** el usuario inicia otra sesión
- **THEN** las gráficas empiezan vacías

### Requirement: Tiempo objetivo por medida
Cada gráfica SHALL dibujar una línea en el objetivo de su medida, con su valor en texto: fin de turno 350 ms, STT 350 ms, primer token 150 ms, primer audio 300 ms y total 800 ms. Los turnos que lo superan MUST distinguirse por algo más que el color.

#### Scenario: Dentro del objetivo
- **WHEN** llega un turno con `stt_ms` de 330
- **THEN** su marca en la gráfica de STT queda por debajo de la línea de 350 ms y con el aspecto de «en meta»

#### Scenario: Sobre el objetivo
- **WHEN** llega un turno con `stt_ms` de 890
- **THEN** su marca cruza la línea de 350 ms y tiene un aspecto distinto, reconocible sin ver el color

### Requirement: Modelo de clonación visible
«Clonar una voz» SHALL mostrar un selector con los modelos de clonación del catálogo, la licencia del elegido y, si no se puede usar, el motivo. Cada voz de la biblioteca MUST indicar su modelo y permitir cambiarlo al editarla, y «Generar audio» MUST indicar qué modelo usará.

#### Scenario: Un solo modelo
- **GIVEN** el catálogo tiene un único modelo de clonación
- **WHEN** el usuario abre el módulo
- **THEN** ve su nombre ya elegido y la indicación de que es el único disponible por ahora

#### Scenario: Varios modelos
- **GIVEN** el catálogo tiene dos modelos disponibles
- **WHEN** el usuario elige el segundo y crea una voz
- **THEN** la biblioteca muestra esa voz con el segundo modelo

#### Scenario: Modelo sin descargar
- **GIVEN** el modelo elegido no está descargado
- **WHEN** el usuario mira el selector
- **THEN** ve el motivo y el comando para descargarlo

### Requirement: Distribución adaptable de «Clonación»
El módulo SHALL adaptarse de 390 a 3440 px sin desplazamiento horizontal: una columna por debajo de 800 px, dos hasta 1700 px y tres desde ahí. En pantallas táctiles los controles MUST medir al menos 44 px de alto.

#### Scenario: Móvil
- **WHEN** la ventana mide 390 px de ancho
- **THEN** se apilan clonar, generar y biblioteca, y ningún texto ni botón se corta

#### Scenario: Portátil
- **WHEN** la ventana mide 1024 o 1440 px de ancho
- **THEN** clonar queda a la izquierda, y generar y biblioteca a la derecha

#### Scenario: Pantalla grande
- **WHEN** la ventana mide 2560 px de ancho
- **THEN** clonar, generar y biblioteca ocupan tres columnas y usan todo el ancho disponible
- **AND** la biblioteca reparte las voces en más de una columna si caben

## MODIFIED Requirements

### Requirement: Transcripción visible
La interfaz SHALL mostrar el texto de cada turno del usuario y de cada respuesta del agente como un dictado: MUST aparecer de forma progresiva a medida que se habla, no de golpe. El mensaje del usuario MUST terminar con la transcripción definitiva y el del agente, con lo que llegó a decir.

#### Scenario: Ver la conversación
- **WHEN** el usuario habla y el agente responde
- **THEN** la interfaz muestra el texto transcrito del usuario y el texto de la respuesta del agente

#### Scenario: Dictado en vivo
- **GIVEN** el STT elegido admite transcripción parcial
- **WHEN** el usuario habla
- **THEN** su mensaje se va escribiendo mientras habla, con un cursor al final, y se corrige en el mismo mensaje cuando llega el texto definitivo

#### Scenario: STT sin transcripción parcial
- **GIVEN** el STT elegido es Whisper
- **WHEN** el usuario habla y termina
- **THEN** su mensaje indica que se le está escuchando y, al llegar la transcripción, el texto se escribe de forma progresiva en menos de un segundo

#### Scenario: Respuesta de varias frases
- **WHEN** el agente responde con dos frases
- **THEN** la segunda no empieza a escribirse hasta que la primera termina de sonar

#### Scenario: Interrupción
- **WHEN** el usuario interrumpe al agente a mitad de una frase
- **THEN** su mensaje deja de escribirse y no aparece el resto

#### Scenario: Voz sin palabras
- **WHEN** se detecta voz pero no se reconoce ninguna palabra
- **THEN** no queda ningún mensaje vacío en la conversación

### Requirement: Distribución adaptable
La interfaz SHALL adaptar su distribución al ancho de la ventana, de 390 a 3440 px, sin desplazamiento horizontal de la página. Las secciones son barra lateral, cabecera, sesión, banda, tareas, medianas, latencia por turno (gráfico y tabla) y conversación.

#### Scenario: Escritorio
- **WHEN** la ventana mide 1440 px de ancho
- **THEN** la barra lateral queda a la izquierda, la conversación a la derecha a toda la altura, y en el centro se apilan sesión, banda, tareas, medianas y latencia por turno

#### Scenario: Ultrawide
- **WHEN** la ventana mide 2560×1080 o 3440×1440
- **THEN** la banda ocupa la izquierda del centro, con las tareas debajo y las medianas, el gráfico y la tabla a su lado
- **AND** se ve todo sin desplazar la página: las tareas y las filas de la tabla que no caben se desplazan dentro de su panel, y el gráfico queda siempre visible

#### Scenario: Móvil
- **WHEN** la ventana mide 390 px de ancho
- **THEN** las secciones se apilan en una columna y todos los controles se pueden usar
