# voice-session Specification

## Purpose

Permitir conversaciones por voz en español o en inglés, en tiempo real y totalmente locales, entre el navegador y el agente, usando el idioma y la combinación de modelos elegidos al iniciar la sesión.

## Requirements

### Requirement: Inicio de sesión con una combinación de modelos

El backend SHALL exponer `POST /session`, que recibe la oferta de conexión de audio del navegador, el idioma y los identificadores de STT, LLM y TTS elegidos, y responde con la respuesta de conexión y un identificador de sesión. Si falta el idioma MUST usar español; si falta una categoría, MUST usar su opción por defecto para el idioma de la sesión.

#### Scenario: Sesión iniciada

- **WHEN** el navegador envía `POST /session` con una oferta válida y `stt`, `llm` y `tts` disponibles
- **THEN** el backend responde 200 con `session_id` y la respuesta de conexión
- **AND** se establece el canal de audio bidireccional

#### Scenario: Selección parcial

- **WHEN** el navegador envía `POST /session` indicando solo `llm`
- **THEN** la sesión usa el `llm` indicado, el idioma español y las opciones por defecto de `stt` y `tts` para español

#### Scenario: Solo idioma inglés

- **WHEN** el navegador envía `POST /session` indicando solo `language: "en"`
- **THEN** la sesión es en inglés y usa las opciones por defecto de `stt`, `llm` y `tts` para inglés

### Requirement: Configuración fija durante la sesión

El idioma y la combinación de modelos de una sesión MUST permanecer iguales mientras la sesión esté activa. Para usar otro idioma u otra combinación, el cliente SHALL iniciar una sesión nueva.

#### Scenario: Cambio de selección con la sesión abierta

- **GIVEN** hay una sesión activa con una combinación A
- **WHEN** el usuario cambia la selección en la interfaz sin iniciar una sesión nueva
- **THEN** la sesión activa sigue usando la combinación A

#### Scenario: El usuario habla en otro idioma

- **GIVEN** hay una sesión activa en español
- **WHEN** el usuario dice una frase en inglés
- **THEN** el agente sigue transcribiendo y respondiendo en español

### Requirement: Una sesión activa a la vez

El backend SHALL mantener como máximo una sesión de voz activa. Al iniciar una sesión nueva MUST cerrar antes la sesión anterior y liberar sus recursos.

#### Scenario: Nueva sesión con otra activa

- **GIVEN** hay una sesión activa
- **WHEN** llega un `POST /session` válido
- **THEN** la sesión anterior se cierra y la nueva queda como única sesión activa

### Requirement: Modelos listos antes del primer turno

El backend MUST cargar y calentar los modelos elegidos antes de declarar la sesión lista, para que la latencia del primer turno no incluya la carga de modelos.

#### Scenario: Primer turno de la sesión

- **GIVEN** la sesión se declaró lista
- **WHEN** el usuario termina su primera frase
- **THEN** el tiempo de respuesta de ese turno no incluye la carga inicial de ningún modelo

### Requirement: Conversación por turnos en el idioma de la sesión

Durante la sesión, el agente SHALL detectar cuándo el usuario habla y cuándo terminó su turno, transcribir el audio en el idioma de la sesión, generar una respuesta breve en ese idioma y reproducirla como audio en el navegador.

#### Scenario: Turno completo en español

- **GIVEN** una sesión activa en español
- **WHEN** el usuario dice una pregunta en español y deja de hablar
- **THEN** el agente responde con audio en español en el navegador

#### Scenario: Turno completo en inglés

- **GIVEN** una sesión activa en inglés
- **WHEN** el usuario dice una pregunta en inglés y deja de hablar
- **THEN** el agente responde con audio en inglés en el navegador

#### Scenario: Pausa breve a mitad de frase

- **GIVEN** una sesión activa
- **WHEN** el usuario hace una pausa corta sin haber terminado la idea
- **THEN** el agente no responde hasta detectar el fin del turno

### Requirement: Interrupción por el usuario

Si el usuario empieza a hablar mientras el agente reproduce su respuesta, el agente MUST detener la reproducción en curso y atender el nuevo turno.

#### Scenario: El usuario interrumpe

- **GIVEN** el agente está reproduciendo una respuesta
- **WHEN** el usuario empieza a hablar
- **THEN** el audio del agente se detiene y el nuevo turno se procesa

### Requirement: Cierre de sesión

La sesión SHALL terminar cuando el cliente la cierre o se pierda la conexión de audio, y el backend MUST liberar los recursos de esa sesión.

#### Scenario: El usuario cierra la sesión

- **WHEN** el usuario pulsa terminar en la interfaz
- **THEN** la conexión de audio se cierra y el backend no mantiene ninguna sesión activa

#### Scenario: Se pierde la conexión

- **WHEN** el navegador se cierra con una sesión activa
- **THEN** el backend detecta la desconexión y libera la sesión

### Requirement: Funcionamiento local

Todo el procesamiento de audio y texto de una sesión MUST ocurrir en la máquina local, sin enviar audio ni texto a servicios externos.

#### Scenario: Sin acceso a internet

- **GIVEN** los modelos ya están descargados y la máquina no tiene internet
- **WHEN** el usuario inicia una sesión y conversa
- **THEN** la conversación funciona igual

### Requirement: El agente no se escucha a sí mismo

Mientras el agente habla, el backend SHALL comparar el audio del micrófono con el que está enviando y descartar el que sea su propia voz, aunque el navegador no cancele el eco. MUST NOT descartar la voz del usuario por parecerse a la del agente, como ocurre con una voz clonada. Con el agente callado, MUST NOT retrasar ni cambiar el audio del micrófono.

#### Scenario: Eco por los altavoces

- **GIVEN** el agente está hablando y su voz vuelve por el micrófono
- **WHEN** el usuario no dice nada
- **THEN** el agente termina su respuesta y no aparece ningún turno del usuario

#### Scenario: Interrupción con eco

- **GIVEN** el agente está hablando y su voz vuelve por el micrófono
- **WHEN** el usuario habla, aunque el agente use su voz clonada
- **THEN** el audio del agente se detiene y el nuevo turno se procesa

### Requirement: Transcripción parcial mientras el usuario habla

Con un STT que admite transcripción parcial, el backend SHALL enviar al cliente, mientras el usuario habla, el texto reconocido hasta ese momento, marcado como provisional. Cada texto provisional MUST sustituir al anterior de la misma intervención. Tras el fin de voz MUST enviarse solo la transcripción definitiva.

#### Scenario: Frase larga

- **GIVEN** una sesión con un STT que admite transcripción parcial
- **WHEN** el usuario habla durante 6 segundos seguidos
- **THEN** el cliente recibe varios textos provisionales antes de que termine y, después, uno definitivo

#### Scenario: Provisional atrasado

- **GIVEN** se está calculando un texto provisional
- **WHEN** el usuario deja de hablar
- **THEN** ese texto se descarta y el siguiente que recibe el cliente es el definitivo

#### Scenario: STT sin transcripción parcial

- **GIVEN** una sesión con Whisper como STT
- **WHEN** el usuario habla
- **THEN** el cliente recibe solo la transcripción definitiva y la conversación funciona como hasta ahora

#### Scenario: Voz clonada en el mismo procesador

- **GIVEN** una sesión con una voz clonada y un STT que comparte con ella la GPU
- **WHEN** el usuario habla
- **THEN** no se calculan textos provisionales

### Requirement: Los textos provisionales no alteran la conversación

Los textos provisionales MUST NOT iniciar ni cerrar turnos, llegar al LLM, interrumpir al agente ni contar en las métricas. Si falla uno, la transcripción definitiva MUST llegar igualmente.

#### Scenario: El LLM solo recibe el texto definitivo

- **WHEN** un turno genera tres textos provisionales y uno definitivo
- **THEN** el mensaje del usuario que recibe el LLM contiene solo el texto definitivo

#### Scenario: Métricas

- **WHEN** termina un turno con textos provisionales
- **THEN** `stt_ms` mide hasta la transcripción definitiva

#### Scenario: Falla un provisional

- **WHEN** falla el cálculo de un texto provisional
- **THEN** la sesión sigue y el turno se transcribe y se responde con normalidad
