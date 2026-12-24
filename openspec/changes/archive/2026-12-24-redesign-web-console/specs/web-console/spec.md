# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
La interfaz SHALL adaptar su distribución al ancho de la ventana, de 390 a 3440 px, sin desplazamiento horizontal de la página. Las secciones son barra lateral, cabecera, sesión, banda, medianas, tabla por turno y conversación.

#### Scenario: Escritorio
- **WHEN** la ventana mide 1440 px de ancho
- **THEN** la barra lateral queda a la izquierda, la conversación a la derecha a toda la altura, y en el centro se apilan sesión, banda, medianas y tabla

#### Scenario: Ultrawide
- **WHEN** la ventana mide 2560×1080 o 3440×1440
- **THEN** la banda ocupa la izquierda del centro con las medianas y la tabla a su lado
- **AND** con hasta cuatro turnos se ve todo sin desplazar la página

#### Scenario: Móvil
- **WHEN** la ventana mide 390 px de ancho
- **THEN** las secciones se apilan en una columna y todos los controles se pueden usar

### Requirement: Banda que reacciona a la voz
La interfaz SHALL mostrar una banda de Möbius animada que se mueve con el audio real del agente: cinta lisa cuando predominan los graves, costillas con los medios y púas con los agudos, con más movimiento a mayor volumen. MUST NOT simular movimiento de voz cuando el agente no suena, y MUST NOT mostrar etiquetas de frecuencias.

#### Scenario: El agente habla
- **GIVEN** hay una sesión lista
- **WHEN** suena la voz del agente
- **THEN** la forma y el movimiento de la banda cambian con el tono y el volumen de esa voz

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
