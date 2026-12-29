# Delta: web-console

## ADDED Requirements

### Requirement: Voces del catálogo en «Clonación»

«Generar audio» y la biblioteca SHALL ofrecer los TTS de serie junto a las voces clonadas, en grupos distinguibles. Los de serie MUST mostrar sus idiomas y su licencia, y MUST NOT ofrecer editar ni borrar. Solo MUST poder elegirse un idioma que la voz hable.

#### Scenario: Generar sin haber clonado

- **GIVEN** no se ha clonado ninguna voz
- **WHEN** el usuario elige un TTS de serie, escribe un texto y pulsa generar
- **THEN** suena el audio y se puede descargar

#### Scenario: Elegir desde la biblioteca

- **WHEN** el usuario pulsa «Generar audio» en una voz de la biblioteca
- **THEN** esa voz queda elegida en «Generar audio» y puede escribir el texto

#### Scenario: Voz de un solo idioma

- **WHEN** el usuario elige una voz que solo habla inglés
- **THEN** el idioma pasa a inglés y el español no se puede elegir

#### Scenario: Conversar con una voz de otro idioma

- **GIVEN** «Voz» está en español
- **WHEN** el usuario pulsa «Usar en conversación» en una voz que solo habla inglés
- **THEN** se abre «Voz» en inglés con esa voz elegida
