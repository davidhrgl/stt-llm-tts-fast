# Delta: web-console

## ADDED Requirements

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
