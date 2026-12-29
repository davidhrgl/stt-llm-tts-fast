## ADDED Requirements

### Requirement: Preparación desde cero

El repositorio SHALL ofrecer un script que compruebe las herramientas necesarias, instale las dependencias del backend y de la interfaz y permita elegir los modelos. MUST poder repetirse sin volver a descargar lo que ya está.

#### Scenario: Faltan herramientas

- **GIVEN** el equipo no tiene uv, Node.js u Ollama
- **WHEN** el usuario ejecuta el script
- **THEN** ve todas las que faltan y cómo instalarlas
- **AND** no se instala nada

### Requirement: Elección de modelos con confirmación

El script de descarga SHALL mostrar todos los modelos del catálogo con su uso, tamaño y licencia, e indicar cuáles son esenciales y cuáles ya están. MUST NOT descargar nada hasta que el usuario elija y confirme, salvo que indique los modelos o «todo» en el propio comando.

#### Scenario: Solo los esenciales

- **GIVEN** no hay ningún modelo descargado
- **WHEN** el usuario pulsa Enter sin escribir nada
- **THEN** se proponen un STT, un LLM y una voz por idioma, con el tamaño total y el espacio libre
- **AND** la descarga empieza solo si confirma

#### Scenario: Elección inválida

- **WHEN** el usuario escribe un número o nombre que no está en la lista
- **THEN** ve cuál no se reconoce y puede volver a elegir

#### Scenario: Sin terminal

- **WHEN** el script se ejecuta sin una terminal y sin indicar modelos
- **THEN** termina con un error que explica las opciones, sin descargar nada

#### Scenario: Una descarga falla

- **WHEN** falla uno de los modelos elegidos
- **THEN** se descargan los demás
- **AND** al final se indica cuál falló y el comando para reintentarlo

### Requirement: Arranque con modelos incompletos

El script de arranque SHALL avisar si faltan las voces predeterminadas y MUST arrancar igualmente, para poder usar otras.

#### Scenario: Faltan las voces de Piper

- **GIVEN** las voces de Piper no están descargadas
- **WHEN** el usuario arranca la aplicación
- **THEN** ve un aviso con el comando para descargarlas y la aplicación arranca
