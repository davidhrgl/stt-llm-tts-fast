# web-console Specification

## Purpose

Dar al usuario una página web, separada del backend, para elegir el idioma y la combinación de modelos, conversar por voz con el agente y comparar la latencia de cada turno.

## Requirements

### Requirement: Selección de idioma
La interfaz SHALL mostrar un selector de idioma (español o inglés) con el idioma por defecto preseleccionado. Al cambiar el idioma, MUST deshabilitar las opciones de modelos que no lo admiten y preseleccionar los valores por defecto de ese idioma.

#### Scenario: Elegir inglés
- **GIVEN** no hay una sesión activa
- **WHEN** el usuario elige inglés
- **THEN** las opciones que no admiten inglés aparecen deshabilitadas
- **AND** cada selector pasa a la opción por defecto para inglés

### Requirement: Selección de modelos
La interfaz SHALL cargar el catálogo del backend y mostrar un selector por categoría (STT, LLM, TTS), con la opción por defecto preseleccionada y las opciones no disponibles deshabilitadas junto a su motivo.

#### Scenario: Cargar la página
- **WHEN** el usuario abre la interfaz con el backend en marcha
- **THEN** ve el selector de idioma y los tres selectores de modelos con las opciones del catálogo, con español y la opción por defecto de cada uno ya elegidos

#### Scenario: Opción no disponible
- **GIVEN** una opción tiene `available: false`
- **WHEN** el usuario abre su selector
- **THEN** la opción aparece deshabilitada y se muestra su motivo

#### Scenario: Backend apagado
- **WHEN** el usuario abre la interfaz y el backend no responde
- **THEN** la interfaz muestra un mensaje de error claro y no permite iniciar sesión

### Requirement: Iniciar y terminar la conversación
La interfaz SHALL permitir iniciar una sesión con el idioma y la combinación seleccionados (pidiendo acceso al micrófono) y terminarla, y MUST mostrar el estado de la sesión: desconectada, conectando, lista o con error.

#### Scenario: Iniciar conversación
- **WHEN** el usuario pulsa iniciar y concede el micrófono
- **THEN** el estado pasa a conectando y luego a lista, y el usuario puede hablar con el agente

#### Scenario: Micrófono denegado
- **WHEN** el usuario niega el acceso al micrófono
- **THEN** la interfaz muestra el error y no inicia la sesión

#### Scenario: Terminar conversación
- **WHEN** el usuario pulsa terminar
- **THEN** el audio se detiene y el estado vuelve a desconectada

### Requirement: Selección bloqueada durante la sesión
Mientras haya una sesión activa, la interfaz MUST bloquear los selectores de idioma y de modelos y mostrar qué idioma y qué combinación están en uso.

#### Scenario: Sesión activa
- **GIVEN** hay una sesión activa
- **WHEN** el usuario intenta cambiar un selector
- **THEN** el selector no se puede modificar y se indican el idioma y la combinación activos

### Requirement: Transcripción visible
La interfaz SHALL mostrar el texto de cada turno del usuario y de cada respuesta del agente a medida que la conversación avanza.

#### Scenario: Ver la conversación
- **WHEN** el usuario habla y el agente responde
- **THEN** la interfaz muestra el texto transcrito del usuario y el texto de la respuesta del agente

### Requirement: Tabla de latencia por turno
La interfaz SHALL mostrar una fila por turno con cada medida de componente y el total hasta el primer audio, y MUST marcar cada fila con una etiqueta de texto según la meta: «En meta» (800 ms o menos), «Sobre meta» (más de 800 ms) o «Incompleto».

#### Scenario: Turno dentro de la meta
- **WHEN** llega un turno con `total_ms` de 650
- **THEN** su fila muestra «650 ms» con la etiqueta «En meta»

#### Scenario: Turno fuera de la meta
- **WHEN** llega un turno con `total_ms` de 1200
- **THEN** su fila muestra «1200 ms» con la etiqueta «Sobre meta»

#### Scenario: Turno incompleto
- **WHEN** llega un turno con `complete: false`
- **THEN** su fila aparece atenuada, sin total y con la etiqueta «Incompleto»

#### Scenario: Tabla más ancha que la pantalla
- **WHEN** la tabla no cabe en el ancho disponible
- **THEN** se desplaza dentro de su tarjeta, sin que la página se desplace en horizontal

### Requirement: Resumen de la sesión
La interfaz SHALL mostrar, para la sesión actual, la mediana de cada medida sobre los turnos completos, con una tarjeta por medida y la del total destacada junto a la meta de 800 ms. MUST indicar cuántos turnos completos se han usado.

#### Scenario: Varios turnos
- **GIVEN** la sesión tiene tres turnos completos
- **WHEN** el usuario mira el resumen
- **THEN** ve la mediana de `turn_detection_ms`, `stt_ms`, `llm_ttft_ms`, `tts_ttfb_ms` y `total_ms` de esos tres turnos
- **AND** el título indica que son tres turnos y la tarjeta del total muestra «meta ≤ 800 ms»

#### Scenario: Sin turnos completos
- **GIVEN** la sesión no tiene turnos completos
- **WHEN** el usuario mira el resumen
- **THEN** cada tarjeta muestra «–» en lugar de una cifra

### Requirement: Identidad visual ollinmind
La interfaz SHALL usar la identidad de la maqueta v4: el símbolo y el nombre ollinmind, la paleta Midnight Navy `#071A52`, Lime Glow `#A7FF83` y Electric Violet `#9D7BFF` con sus apoyos Navy noche `#030E33`, Hielo `#EEF2FF` y Cobalto `#1E3A8A`, y la tipografía IBM Plex Mono. MUST NOT usar texto violeta sobre lima ni texto lima sobre un fondo claro.

#### Scenario: Comparación con la maqueta
- **WHEN** se compara la interfaz con las capturas de referencia, en el mismo modo, ancho y estado de sesión
- **THEN** coinciden la distribución, los colores, la tipografía y los componentes

#### Scenario: Acción principal
- **WHEN** el usuario mira la tarjeta de sesión
- **THEN** el botón de iniciar o terminar es el elemento violeta de la tarjeta

### Requirement: Modo claro y oscuro
La interfaz SHALL ofrecer un modo claro y uno oscuro, con un botón en la cabecera para cambiar entre ellos. MUST seguir la preferencia del sistema mientras el usuario no elija y MUST recordar su elección entre visitas.

#### Scenario: Primera visita
- **GIVEN** el usuario nunca ha elegido un modo y su sistema usa el modo claro
- **WHEN** abre la interfaz
- **THEN** aparece en modo claro desde el primer momento, sin mostrar antes el oscuro

#### Scenario: Cambiar de modo
- **GIVEN** la interfaz está en modo oscuro
- **WHEN** el usuario pulsa el botón de modo
- **THEN** toda la interfaz, incluida la banda, pasa a modo claro
- **AND** al recargar la página sigue en modo claro

#### Scenario: Cambiar de modo durante una conversación
- **GIVEN** hay una sesión activa
- **WHEN** el usuario cambia de modo
- **THEN** la conversación y el audio continúan sin interrupción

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

### Requirement: Aviso del estado de la voz
La interfaz SHALL mostrar sobre la banda un aviso de texto con lo que ocurre en la conversación: «Sin sesión», «Conectando…», «Escuchando», «Agente hablando» o «Micrófono silenciado».

#### Scenario: Turno de conversación
- **GIVEN** hay una sesión lista con el micrófono activo
- **WHEN** el agente empieza a hablar y después termina
- **THEN** el aviso pasa de «Escuchando» a «Agente hablando» y vuelve a «Escuchando»

#### Scenario: Silenciado mientras el agente habla
- **GIVEN** el micrófono está silenciado
- **WHEN** el agente habla y después termina
- **THEN** el aviso muestra «Agente hablando» mientras suena y luego «Micrófono silenciado»

### Requirement: Silenciar el micrófono
La interfaz SHALL mostrar un botón de micrófono en la parte baja de la banda, habilitado solo con la sesión lista, que silencia y reactiva el micrófono sin terminar la sesión. Mientras esté silenciado, el audio del usuario MUST NOT llegar al agente.

#### Scenario: Sin sesión lista
- **WHEN** el estado es desconectada, conectando o con error
- **THEN** el botón aparece atenuado y no se puede pulsar

#### Scenario: Silenciar
- **GIVEN** hay una sesión lista con el micrófono activo
- **WHEN** el usuario pulsa el botón y habla
- **THEN** el botón pasa a violeta con el icono tachado y no aparece ningún turno nuevo del usuario

#### Scenario: Reactivar
- **GIVEN** el micrófono está silenciado
- **WHEN** el usuario vuelve a pulsar el botón y habla
- **THEN** el agente lo escucha y responde en la misma sesión

#### Scenario: Sesión nueva
- **GIVEN** el usuario terminó una sesión con el micrófono silenciado
- **WHEN** inicia otra sesión
- **THEN** el micrófono empieza activo

### Requirement: Sin recursos externos
La interfaz MUST NOT pedir tipografías, iconos, código ni otros recursos fuera de la máquina, ni al cargar ni durante una sesión.

#### Scenario: Cargar y conversar
- **WHEN** el usuario abre la interfaz y mantiene una conversación
- **THEN** todas las peticiones de red van a la propia máquina
- **AND** el texto se ve en IBM Plex Mono y los iconos aparecen como iconos

### Requirement: Accesibilidad de la interfaz
La interfaz SHALL poder usarse con teclado, con foco visible y un nombre accesible en los botones que solo tienen icono. El texto activo MUST tener un contraste mínimo de 4,5:1 en los dos modos. MUST respetar las preferencias del sistema de reducir el movimiento y la transparencia.

#### Scenario: Uso con teclado
- **WHEN** el usuario recorre la interfaz con el tabulador
- **THEN** llega a los selectores, al botón de sesión, al micrófono habilitado y al botón de modo, y ve cuál tiene el foco

#### Scenario: Movimiento reducido
- **GIVEN** el sistema pide reducir el movimiento
- **WHEN** el agente habla
- **THEN** la banda permanece quieta y el aviso de texto sigue indicando «Agente hablando»

#### Scenario: Transparencia reducida
- **GIVEN** el sistema pide reducir la transparencia
- **WHEN** el usuario abre la interfaz
- **THEN** los paneles y las tarjetas usan fondos opacos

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
