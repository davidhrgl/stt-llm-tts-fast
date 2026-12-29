# Delta: web-console

## ADDED Requirements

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
