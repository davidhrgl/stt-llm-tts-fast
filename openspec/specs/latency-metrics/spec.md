# latency-metrics Specification

## Purpose

Medir cuánto tarda cada componente del agente en cada turno y entregar esas cifras a la interfaz, para comparar combinaciones de modelos contra la meta de 500–800 ms hasta el primer audio.

## Requirements

### Requirement: Métricas por turno y por componente
Por cada turno del usuario, el backend SHALL medir en milisegundos: la espera de fin de turno, el STT, el primer token del LLM, el primer audio del TTS y el total hasta el primer audio. El inicio de todas las medidas es el instante en que se detecta que el usuario dejó de hablar.

#### Scenario: Turno medido
- **GIVEN** una sesión activa
- **WHEN** el usuario termina un turno y el agente responde con audio
- **THEN** el backend produce un registro con `turn_detection_ms`, `stt_ms`, `llm_ttft_ms`, `tts_ttfb_ms` y `total_ms`

### Requirement: Definición del total hasta el primer audio
`total_ms` MUST medir desde que se detecta que el usuario dejó de hablar hasta que el primer fragmento de audio de la respuesta sale del backend hacia el navegador.

#### Scenario: Total consistente
- **WHEN** se registra un turno completo
- **THEN** `total_ms` es mayor o igual que cada una de las medidas de componente del mismo turno

### Requirement: Entrega en tiempo real a la interfaz
El backend SHALL enviar el registro de cada turno al cliente de la sesión por el mismo canal de la conexión en cuanto el turno tenga su primer audio, junto con el número de turno, el idioma y la combinación de modelos de la sesión.

#### Scenario: Métricas recibidas en el navegador
- **GIVEN** una sesión activa con la interfaz conectada
- **WHEN** el agente empieza a responder un turno
- **THEN** la interfaz recibe ese turno con su número, sus medidas, el idioma y los identificadores de STT, LLM y TTS

### Requirement: Turnos incompletos
Si un turno no llega a producir audio (por ejemplo, porque el usuario interrumpe antes), el registro MUST marcarse como incompleto y dejar vacías las medidas que no ocurrieron, en lugar de omitirse o inventar valores.

#### Scenario: Interrupción antes del primer audio
- **GIVEN** el agente está generando una respuesta
- **WHEN** el usuario vuelve a hablar antes de que salga el primer audio
- **THEN** el turno se registra con `complete: false` y `total_ms` vacío

### Requirement: Registro de métricas en el backend
El backend SHALL escribir cada registro de turno en su log, para revisar las cifras aunque la interfaz no esté abierta.

#### Scenario: Revisar el log
- **WHEN** termina un turno
- **THEN** el log del backend contiene una línea con el número de turno, el idioma, la combinación de modelos y las medidas

### Requirement: Turnos que delegan
Un turno que crea una tarea SHALL medirse hasta el primer audio del aviso de inicio y MUST indicar que fue delegado. Las medidas que no ocurrieron MUST quedar vacías y no contar en sus medianas.

#### Scenario: Turno delegado
- **WHEN** el usuario pide un análisis y el agente avisa de que empieza
- **THEN** el registro tiene `delegated: true` y un `total_ms` medido hasta ese aviso

### Requirement: Avisos espontáneos sin turno
Cuando el agente cuente el resultado de una tarea sin que el usuario acabe de hablar, el backend MUST NOT registrar un turno ni alterar las medidas de otro.

#### Scenario: Resultado de una tarea
- **GIVEN** la sesión tiene tres turnos registrados
- **WHEN** el agente cuenta el resultado de una tarea
- **THEN** la sesión sigue teniendo tres turnos y las mismas medianas
