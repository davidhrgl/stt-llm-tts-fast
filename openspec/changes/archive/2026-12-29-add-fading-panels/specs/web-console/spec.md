# Delta: web-console

## ADDED Requirements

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
