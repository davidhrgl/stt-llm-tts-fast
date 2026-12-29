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

### Requirement: Voces del catálogo en «Clonación»

«Generar audio» SHALL ofrecer los TTS de serie junto a las voces clonadas, en grupos distinguibles, y MUST mostrar la licencia del elegido. La biblioteca SHALL mostrar solo las voces clonadas. Solo MUST poder elegirse un idioma que la voz hable.

#### Scenario: Generar sin haber clonado

- **GIVEN** no se ha clonado ninguna voz
- **WHEN** el usuario elige un TTS de serie, escribe un texto y pulsa generar
- **THEN** suena el audio y se puede descargar

#### Scenario: Elegir desde la biblioteca

- **WHEN** el usuario pulsa «Generar audio» en una de sus voces de la biblioteca
- **THEN** esa voz queda elegida en «Generar audio» y puede escribir el texto

#### Scenario: Voz de un solo idioma

- **WHEN** el usuario elige una voz que solo habla inglés
- **THEN** el idioma pasa a inglés y el español no se puede elegir

### Requirement: Textos para grabar

«Clonar una voz» SHALL ofrecer varios textos para leer, al menos dos con números. Cada uno MUST poder leerse en menos de 30 segundos y MUST escribir los números en letras, para que la transcripción coincida con el audio.

#### Scenario: Elegir otro texto

- **WHEN** el usuario elige otro texto y graba
- **THEN** la transcripción es la del texto que leyó, salvo que él la haya escrito o corregido

#### Scenario: Grabar varios fragmentos

- **WHEN** el usuario termina una grabación
- **THEN** queda elegido el texto siguiente para grabar otro fragmento

#### Scenario: Grabación cortada

- **WHEN** la grabación se detiene sola a los 30 segundos
- **THEN** el módulo pide quitar de la transcripción lo que no se llegó a leer

### Requirement: Lista de grabaciones para clonar

«Clonar una voz» SHALL guardar cada grabación y cada archivo en una lista mientras la página esté abierta. Cada audio MUST poder escucharse, elegirse, eliminarse y corregir su transcripción. La voz se crea con los audios elegidos, y el módulo MUST mostrar cuántos son y cuánto suman frente al máximo.

#### Scenario: Eliminar una grabación

- **GIVEN** hay dos grabaciones en la lista
- **WHEN** el usuario elimina una
- **THEN** desaparece y la otra se conserva con su texto

#### Scenario: Clonar con varios audios

- **GIVEN** hay tres grabaciones y el usuario ha elegido dos
- **WHEN** crea la voz
- **THEN** la voz usa solo esas dos y la biblioteca lo indica

#### Scenario: Ninguna elegida o demasiado audio

- **WHEN** no hay ningún audio elegido, o los elegidos superan el máximo
- **THEN** el botón de crear está deshabilitado y se dice el motivo

#### Scenario: Probar otra combinación

- **WHEN** el usuario acaba de crear una voz
- **THEN** la lista sigue ahí para crear otra con audios distintos

### Requirement: Botones de Clonación según la guía de componentes

Los botones de «Clonación» SHALL usar los estilos de la guía de componentes en los modos claro y oscuro: primario para crear la voz y generar el audio, secundario para la acción principal de cada bloque, y contorno para el resto. Mientras están habilitados, su borde o su fondo MUST tener un contraste de 3:1 con la tarjeta, y su texto, de 4,5:1.

#### Scenario: Botones de una voz

- **WHEN** el usuario mira una voz de su biblioteca
- **THEN** «Generar audio» aparece relleno y las demás acciones con contorno

#### Scenario: Botón deshabilitado

- **WHEN** una acción no está disponible
- **THEN** su botón usa el estilo deshabilitado y no parece activo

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

### Requirement: Difuminado de lo más antiguo

La conversación, las tareas y la tabla de latencia SHALL difuminar de forma gradual, sin cortes visibles, sus elementos más antiguos: arriba en la conversación y abajo en las otras dos. MUST NOT difuminar nada si no hay más contenido más allá de ese borde.

#### Scenario: Leer lo antiguo

- **GIVEN** la conversación tiene mensajes difuminados arriba
- **WHEN** el usuario se desplaza hasta el principio
- **THEN** los ve nítidos

#### Scenario: Todo cabe

- **WHEN** el contenido de un panel cabe entero
- **THEN** no hay nada difuminado

#### Scenario: Teclado

- **WHEN** el foco del teclado llega a un elemento desenfocado
- **THEN** ese elemento se muestra sin desenfoque

### Requirement: Tabla con lo reciente arriba y la mediana fija

La tabla de latencia SHALL mostrar primero el turno más reciente. La cabecera y la mediana MUST seguir visibles y sin difuminar al desplazar los turnos, y sus columnas MUST seguir alineadas.

#### Scenario: Muchos turnos

- **GIVEN** hay más turnos de los que caben en el panel
- **WHEN** el usuario desplaza la tabla
- **THEN** solo se mueven los turnos; la cabecera y la mediana no

### Requirement: Banda verde mientras habla el usuario

La banda SHALL teñirse del verde de la paleta mientras el usuario habla, con una transición gradual. MUST conservar sus colores habituales cuando habla el agente, cuando nadie habla y cuando solo hay ruido.

#### Scenario: El usuario habla

- **GIVEN** hay una sesión lista y el agente está callado
- **WHEN** el usuario habla
- **THEN** la banda se pone verde y, al callar, vuelve a sus colores

#### Scenario: Micrófono abierto en silencio

- **WHEN** el micrófono está activo y nadie habla
- **THEN** la banda conserva sus colores

#### Scenario: Movimiento reducido

- **GIVEN** el sistema pide reducir el movimiento
- **WHEN** el usuario habla
- **THEN** la banda se pone verde sin moverse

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
