# Spec Delta

## ADDED Requirements

### Requirement: Panel de tareas
La interfaz SHALL mostrar un panel «Tareas» con una tarjeta por cada tarea de la sesión, la más reciente primero. Cada tarjeta MUST mostrar el título, el estado en texto, la indicación «Datos de prueba» y, al terminar, el resumen del resultado o el motivo del error.

#### Scenario: Sin tareas
- **WHEN** la sesión no tiene tareas
- **THEN** el panel explica con un ejemplo qué se puede pedir

#### Scenario: Varias tareas
- **GIVEN** hay dos tareas en curso y una presentada
- **WHEN** el usuario mira el panel
- **THEN** ve tres tarjetas, cada una con su propio estado

#### Scenario: Tarea lista que espera su turno
- **WHEN** una tarea termina mientras el usuario habla
- **THEN** su tarjeta muestra «Lista, espera una pausa» y pasa a «Presentada» cuando el agente la cuenta

#### Scenario: LLM sin tareas
- **GIVEN** el LLM elegido no admite tareas
- **WHEN** el usuario mira el selector de LLM y el panel
- **THEN** los dos indican que ese modelo no admite tareas

### Requirement: Ciclo de trabajo del subagente
Mientras una tarea trabaja, su tarjeta SHALL mostrar un anillo en movimiento y la lista de pasos, con el paso actual destacado y la duración de los terminados. El anillo MUST detenerse al terminar la tarea.

#### Scenario: Seguir el ciclo
- **WHEN** un subagente consulta datos, los analiza y crea un gráfico
- **THEN** la tarjeta muestra cada paso al empezar, por ejemplo «Consultando ausentismo», y lo marca como hecho al terminar

#### Scenario: Movimiento reducido
- **GIVEN** el sistema pide reducir el movimiento
- **WHEN** hay una tarea en curso
- **THEN** el anillo no gira y el estado y los pasos siguen actualizándose en texto

### Requirement: Contador de tareas en curso
La interfaz SHALL mostrar sobre la banda cuántas tareas hay en curso, sin tapar el aviso del estado de la voz. MUST ocultarse cuando no hay ninguna.

#### Scenario: Dos tareas
- **WHEN** hay dos tareas en curso
- **THEN** sobre la banda se lee «2 tareas en curso» junto al aviso de la voz

### Requirement: Gráficos en la conversación
La interfaz SHALL mostrar cada gráfico en la conversación cuando el agente empiece a contar su resultado, con título, imagen, interpretación en texto y un enlace para verlo a tamaño completo. La imagen MUST tener texto alternativo.

#### Scenario: Presentar un gráfico
- **WHEN** el agente empieza a contar una tarea que creó un gráfico
- **THEN** el gráfico aparece en la conversación mientras el agente lo explica

#### Scenario: La imagen no carga
- **WHEN** la imagen no se puede cargar
- **THEN** la tarjeta conserva el título y la interpretación

### Requirement: Avisos de tareas accesibles
Los cambios de estado de una tarea SHALL anunciarse a los lectores de pantalla sin mover el foco. Los pasos intermedios MUST NOT anunciarse.

#### Scenario: Termina una tarea
- **GIVEN** el usuario usa un lector de pantalla
- **WHEN** una tarea pasa a lista
- **THEN** se anuncian su título y su estado, y el foco no cambia

## MODIFIED Requirements

### Requirement: Distribución adaptable
La interfaz SHALL adaptar su distribución al ancho de la ventana, de 390 a 3440 px, sin desplazamiento horizontal de la página. Las secciones son barra lateral, cabecera, sesión, banda, tareas, medianas, tabla por turno y conversación.

#### Scenario: Escritorio
- **WHEN** la ventana mide 1440 px de ancho
- **THEN** la barra lateral queda a la izquierda, la conversación a la derecha a toda la altura, y en el centro se apilan sesión, banda, tareas, medianas y tabla

#### Scenario: Ultrawide
- **WHEN** la ventana mide 2560×1080 o 3440×1440
- **THEN** la banda ocupa la izquierda del centro, con las tareas debajo y las medianas y la tabla a su lado
- **AND** con hasta cuatro turnos se ve todo sin desplazar la página, y las tareas que no caben se desplazan dentro de su panel

#### Scenario: Móvil
- **WHEN** la ventana mide 390 px de ancho
- **THEN** las secciones se apilan en una columna y todos los controles se pueden usar

### Requirement: Banda que reacciona a la voz
La interfaz SHALL mostrar una banda de Möbius animada que se mueve con el audio real de quien habla, el usuario o el agente: cinta lisa cuando predominan los graves, costillas con los medios y púas con los agudos, con más movimiento a mayor volumen. MUST NOT simular movimiento de voz cuando nadie habla, y MUST NOT mostrar etiquetas de frecuencias.

#### Scenario: El agente habla
- **GIVEN** hay una sesión lista
- **WHEN** suena la voz del agente
- **THEN** la forma y el movimiento de la banda cambian con el tono y el volumen de esa voz

#### Scenario: El usuario habla
- **GIVEN** hay una sesión lista con el micrófono activo y el agente callado
- **WHEN** el usuario habla
- **THEN** la forma y el movimiento de la banda cambian con el tono y el volumen de su voz

#### Scenario: Cambio de turno
- **WHEN** el usuario termina de hablar y el agente empieza a responder
- **THEN** la banda pasa de una voz a la otra sin saltos bruscos

#### Scenario: Suenan los dos
- **WHEN** suena el agente y el micrófono también capta sonido
- **THEN** la banda sigue la voz del agente hasta que este se calla

#### Scenario: Micrófono silenciado
- **GIVEN** el micrófono está silenciado y el agente callado
- **WHEN** el usuario habla
- **THEN** la banda permanece en calma

#### Scenario: Ruido de fondo
- **GIVEN** nadie habla en una habitación con ruido normal
- **WHEN** el micrófono está activo
- **THEN** la banda permanece en calma

#### Scenario: El agente calla
- **GIVEN** el agente estaba hablando
- **WHEN** termina o el usuario lo interrumpe
- **THEN** la banda vuelve con suavidad a la cinta lisa en calma

#### Scenario: Sin sesión
- **WHEN** no hay una sesión lista
- **THEN** la banda aparece atenuada y en calma

#### Scenario: Navegador sin soporte gráfico
- **GIVEN** el navegador no puede dibujar la banda
- **WHEN** el usuario abre la interfaz
- **THEN** el resto de la interfaz funciona y se puede conversar con normalidad
