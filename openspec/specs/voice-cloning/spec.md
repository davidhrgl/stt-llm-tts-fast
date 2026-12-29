# voice-cloning Specification

## Purpose

Permitir que el agente hable con la voz del usuario: crear una voz a partir de un fragmento corto de audio, gestionarla, generar audio y usarla como TTS, con consentimiento y sin que el audio salga de la máquina.

## Requirements

### Requirement: Crear una voz a partir de un fragmento

El backend SHALL exponer `POST /voices`, que recibe un nombre, un fragmento de audio, la confirmación de consentimiento y, de forma opcional, su transcripción y el modelo de clonación. Responde con la voz creada: `id`, `name`, `transcript`, `duration_seconds`, `created_at` y `model`. La voz MUST seguir existiendo tras reiniciar el backend.

#### Scenario: Voz creada

- **WHEN** un cliente envía un nombre, un fragmento válido de 12 segundos, su transcripción y el consentimiento
- **THEN** el backend responde 201 con la voz y su `id`
- **AND** `GET /voices` la incluye

#### Scenario: Reinicio del backend

- **GIVEN** existe una voz creada
- **WHEN** el backend se reinicia
- **THEN** `GET /voices` la sigue incluyendo

#### Scenario: Audio grabado en el navegador

- **WHEN** el fragmento llega en el formato con el que graba el navegador (WebM o MP4) o como WAV, MP3 o M4A
- **THEN** la voz se crea igual

### Requirement: Validación del fragmento

El backend SHALL aceptar fragmentos de 5 a 30 segundos, con volumen suficiente, sin saturación y de 20 MB como máximo. Si no se cumple, MUST responder con un error 4xx que diga qué corregir, y MUST NOT guardar nada.

#### Scenario: Fragmento demasiado corto

- **WHEN** el fragmento dura 3 segundos
- **THEN** el backend responde con un error 4xx que indica la duración mínima
- **AND** `GET /voices` no cambia

#### Scenario: Fragmento demasiado largo

- **WHEN** el fragmento dura 45 segundos
- **THEN** el backend responde con un error 4xx que indica la duración máxima

#### Scenario: Fragmento casi en silencio

- **WHEN** el fragmento apenas tiene volumen
- **THEN** el backend responde con un error 4xx que pide grabar más cerca del micrófono

#### Scenario: Fragmento saturado

- **WHEN** el fragmento tiene la señal recortada por exceso de volumen
- **THEN** el backend responde con un error 4xx que pide grabar con menos volumen

#### Scenario: Archivo que no es audio

- **WHEN** el archivo no se puede leer como audio
- **THEN** el backend responde con un error 4xx que lo explica

### Requirement: Consentimiento para clonar

El backend MUST rechazar la creación de una voz sin la confirmación explícita de que es propia o de que se tiene permiso para usarla, y SHALL guardar con la voz la fecha de esa confirmación.

#### Scenario: Sin confirmación

- **WHEN** un cliente envía un fragmento válido sin confirmar el consentimiento
- **THEN** el backend responde con un error 4xx que lo pide y no guarda nada

### Requirement: Transcripción del fragmento

Cada voz SHALL tener la transcripción de su fragmento. Si no se envía, el backend MUST obtenerla con un modelo de STT local. `PATCH /voices/{id}` SHALL permitir corregir la transcripción y el nombre.

#### Scenario: Transcripción automática

- **GIVEN** Whisper small está descargado
- **WHEN** un cliente crea una voz sin enviar la transcripción
- **THEN** la respuesta incluye en `transcript` lo que se dice en el fragmento

#### Scenario: Corregir la transcripción

- **GIVEN** la transcripción automática tiene una palabra equivocada
- **WHEN** un cliente envía `PATCH /voices/{id}` con el texto corregido
- **THEN** las síntesis siguientes usan el texto corregido

#### Scenario: Fragmento sin palabras

- **WHEN** no se envía la transcripción y no se reconoce ninguna palabra
- **THEN** el backend responde con un error 4xx que pide otro fragmento o escribir el texto

### Requirement: Listar y borrar voces

El backend SHALL exponer `GET /voices` con las voces creadas y `DELETE /voices/{id}` para borrar una. Borrar MUST eliminar del disco el fragmento, la transcripción y cualquier dato derivado. Una voz en uso MUST NOT poder borrarse.

#### Scenario: Borrar una voz

- **GIVEN** existe una voz que no está en uso
- **WHEN** un cliente la borra
- **THEN** desaparece de `GET /voices` y del catálogo, y no queda ningún archivo suyo en disco

#### Scenario: Voz en uso

- **GIVEN** la sesión activa usa una voz clonada
- **WHEN** un cliente intenta borrarla
- **THEN** el backend responde 409 y la voz se conserva

#### Scenario: Voz desconocida

- **WHEN** un cliente pide, corrige o borra una voz que no existe
- **THEN** el backend responde 404

### Requirement: Generar audio con una voz

El backend SHALL exponer `POST /voices/{id}/speech`, que recibe un texto de hasta 1000 caracteres y un idioma y responde con el audio de ese texto dicho con la voz. Con una sesión activa MUST responder 409, para no competir por la GPU con la conversación.

#### Scenario: Texto corto

- **GIVEN** no hay una sesión activa y el modelo está descargado
- **WHEN** un cliente envía un texto en español
- **THEN** recibe un WAV que dice ese texto con la voz clonada

#### Scenario: Texto de varias frases

- **WHEN** un cliente envía un texto de varias frases, dentro del límite
- **THEN** el audio las dice todas, en orden

#### Scenario: Texto demasiado largo

- **WHEN** el texto supera los 1000 caracteres
- **THEN** el backend responde con un error 4xx que indica el máximo

#### Scenario: Sesión activa

- **GIVEN** hay una sesión activa
- **WHEN** un cliente pide generar audio
- **THEN** el backend responde 409 con el motivo y la conversación no se ve afectada

#### Scenario: Modelo sin descargar

- **GIVEN** el modelo de clonación no está descargado
- **WHEN** un cliente pide generar audio
- **THEN** el backend responde con un error que indica el comando para descargarlo

### Requirement: Escuchar el fragmento original

El backend SHALL exponer `GET /voices/{id}/reference` con el fragmento guardado de la voz, para compararlo con el audio generado.

#### Scenario: Comparar con el original

- **GIVEN** existe una voz
- **WHEN** un cliente pide su fragmento
- **THEN** recibe el WAV guardado

### Requirement: Conversar con una voz clonada

Una sesión que elige una voz clonada como TTS SHALL decir todas las respuestas del agente con esa voz, en el idioma de la sesión. El usuario MUST poder interrumpirla igual que con los demás TTS.

#### Scenario: Conversación en español

- **GIVEN** existe una voz clonada y el modelo está descargado
- **WHEN** se inicia una sesión en español con esa voz y el usuario habla
- **THEN** el agente responde en español con la voz clonada
- **AND** el turno registra el primer audio del TTS como con las demás opciones

#### Scenario: Conversación en inglés con un fragmento en español

- **GIVEN** la voz se creó con un fragmento en español
- **WHEN** se inicia una sesión en inglés con ella
- **THEN** el agente responde en inglés con esa voz

#### Scenario: Interrupción

- **GIVEN** el agente está hablando con la voz clonada
- **WHEN** el usuario empieza a hablar
- **THEN** el agente se calla y el turno siguiente se transcribe y se responde con normalidad

### Requirement: Sin sustitución de la voz

Si la voz elegida no se puede usar, el backend MUST informar del error y MUST NOT hablar con otra voz en su lugar.

#### Scenario: Faltan los archivos de la voz

- **GIVEN** el fragmento de una voz se borró a mano del disco
- **WHEN** un cliente pide una sesión con esa voz
- **THEN** el backend responde con un error 4xx que nombra la categoría `tts` y no inicia ninguna sesión

#### Scenario: Falla la síntesis

- **WHEN** la síntesis de una frase falla durante la conversación
- **THEN** se informa del error y esa frase no suena con otra voz

### Requirement: Privacidad de las voces

Los fragmentos, sus transcripciones y las voces MUST procesarse y guardarse solo en la máquina local, y MUST quedar fuera del control de versiones.

#### Scenario: Sin acceso a internet

- **GIVEN** los modelos están descargados y la máquina no tiene internet
- **WHEN** se crea una voz y se genera un audio
- **THEN** funciona igual que con acceso a internet

#### Scenario: Control de versiones

- **GIVEN** existe una voz creada
- **WHEN** se consulta el estado de git
- **THEN** ningún archivo de la voz aparece como cambio pendiente

### Requirement: Generar audio con un TTS de serie

El backend SHALL exponer `POST /speech`, que recibe el id de un TTS de serie del catálogo, un texto de hasta 1000 caracteres y un idioma, y responde con el WAV. Con una sesión activa MUST responder 409. MUST NOT sustituir la voz pedida por otra.

#### Scenario: Audio con cada TTS

- **GIVEN** no hay una sesión activa y el modelo está descargado
- **WHEN** un cliente pide un texto en un idioma que la voz habla
- **THEN** recibe un WAV que dice ese texto con esa voz

#### Scenario: Idioma que la voz no habla

- **WHEN** un cliente pide inglés con una voz solo española
- **THEN** el backend responde con un error 4xx que lo explica

#### Scenario: Voz desconocida o sin descargar

- **WHEN** la voz no existe o falta su modelo
- **THEN** el backend responde con un error que dice el motivo y no genera nada

#### Scenario: Sesión activa

- **GIVEN** hay una sesión activa
- **WHEN** un cliente pide generar audio
- **THEN** el backend responde 409 y la conversación no se ve afectada

### Requirement: Crear una voz con varios audios

`POST /voices` SHALL aceptar varios audios, cada uno con su transcripción opcional, y crear una sola voz con todos en el orden recibido. Cada audio MUST cumplir la validación del fragmento, y entre todos MUST NOT superar 50 segundos. La voz SHALL indicar en `clips` cuántos audios la forman.

#### Scenario: Dos audios

- **WHEN** un cliente envía dos audios válidos de 20 segundos con sus transcripciones
- **THEN** se crea una voz cuyo fragmento y cuya transcripción contienen los dos, en orden

#### Scenario: Un audio no sirve

- **WHEN** el segundo de tres audios dura 3 segundos
- **THEN** el backend responde con un error 4xx que dice cuál es y por qué, y no guarda nada

#### Scenario: Demasiado audio

- **WHEN** los audios suman más de 50 segundos
- **THEN** el backend responde con un error 4xx que indica el máximo

#### Scenario: Falta una transcripción

- **WHEN** solo uno de los audios llega sin transcripción
- **THEN** se transcribe ese y se respeta el texto de los demás

### Requirement: Modelo de clonación de cada voz

Cada voz SHALL guardar el modelo que la clona. Si no se indica al crearla, MUST ser el modelo por defecto. `PATCH /voices/{id}` SHALL permitir cambiarlo sin volver a grabar. Ese modelo MUST usarse al generar audio y al conversar con la voz.

#### Scenario: Crear sin indicar modelo

- **WHEN** un cliente crea una voz sin indicar el modelo
- **THEN** la respuesta trae en `model` el modelo por defecto

#### Scenario: Voz anterior a este cambio

- **GIVEN** existe una voz guardada sin modelo
- **WHEN** un cliente hace `GET /voices`
- **THEN** la voz aparece con el modelo por defecto y se puede usar sin volver a crearla

#### Scenario: Modelo desconocido

- **WHEN** un cliente crea o corrige una voz con un modelo que no existe
- **THEN** el backend responde con un error 4xx que lo indica y no guarda nada

#### Scenario: El modelo de la voz ya no está en el catálogo

- **GIVEN** una voz usa un modelo que se retiró del catálogo
- **WHEN** un cliente pide generar audio con ella
- **THEN** el backend responde con un error que pide elegir otro modelo, sin usar uno distinto por su cuenta
