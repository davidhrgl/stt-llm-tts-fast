# Delta: web-console

## ADDED Requirements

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
