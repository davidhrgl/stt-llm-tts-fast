# Design

## Context

El pipeline (`backend/app/pipeline.py`) no tiene herramientas y la sesión (`session.py`) ya usa `WorkerRunner` y el canal RTVI para enviar métricas. Todo corre en un M1 Pro de 16 GB con un solo Ollama. Versión instalada: Pipecat 1.18.0.

Lo medido en esta máquina antes de diseñar, en texto y en español:

| Prueba | Resultado |
|---|---|
| Qwen3 1.7B decide delegar | 0 de 18 |
| Qwen3 4B decide delegar, con ejemplos en la instrucción | 18 de 18; ninguna delegación de más en 18 |
| Qwen3 4B como subagente, con 7 herramientas de RR. HH. | 12 de 12 usan las necesarias; 1,4–4,4 s sin demoras simuladas |
| Primer token del agente, solo | 0,08 s |
| Primer token con un subagente activo, Ollama con 1 petición a la vez | mediana 1,26 s, máximo 3,07 s |
| Primer token con un subagente activo, Ollama con 2 peticiones a la vez | mediana 0,06 s, máximo 0,26 s |
| Crear workers con la sesión en marcha, varios a la vez | funciona, y se cierran con la sesión |

Lo medido después de implementarlo está en «Resultados».

## Goals / Non-Goals

**Goals:**

- Que el trabajo de los subagentes no suba la latencia de la conversación.
- Que lo que puede fallar en un modelo de 4B (avisar, elegir el tipo de gráfico, copiar cifras) lo resuelva el código.
- Una frontera clara entre tareas y herramientas, para cambiar los datos ficticios por sistemas reales más adelante.

**Non-Goals:**

- Un sistema general de agentes o una cola persistente.
- Que el subagente use otro modelo distinto del agente.

## Decisions

### 1. Un worker de Pipecat por tarea

El LLM principal recibe una sola herramienta, `start_task(title)`. Un `TaskManager` por sesión crea un `BaseWorker` con nombre único (`task-1`, `task-2`…), lo añade con `runner.add_workers()`, le envía el trabajo por el bus en memoria y lo detiene con `stop()` al acabar.

- *Un único worker que atiende todo:* también admite trabajos simultáneos, pero no cumple «crear el subagente» ni aísla el estado de cada tarea.
- *Kafka o webhooks:* añaden un servicio sin aportar nada dentro de un solo proceso. El bus de Pipecat se puede cambiar por Redis si algún día los subagentes salen a otra máquina.
- `end()` y `cancel()` de un worker terminan **toda la sesión**; aquí solo se usa `stop()`.

Dos comportamientos comprobados que el código debe cubrir: una excepción en el worker no llega a quien espera (solo vence el tiempo), y un trabajo cancelado devuelve un resultado vacío sin error. Por eso el worker captura sus errores, controla él mismo el límite de 60 s y responde siempre con un estado explícito.

### 2. La herramienta contesta al instante y el resultado llega aparte

`start_task` crea la tarea, dice el aviso con `TTSSpeakFrame` y termina con `run_llm=False`. El aviso es una frase fija con el título, porque el 4B no siempre avisaba por su cuenta. El modelo solo escribe el título: escribir también la petición completa retrasaba el aviso, y las palabras del usuario ya están en el contexto.

- *Herramienta asíncrona de Pipecat* (`cancel_on_interruption=False`), la opción recomendada al principio: ya espera a que nadie hable, pero si la tarea termina mientras el usuario habla, el resultado entra en el mismo turno que su pregunta y el modelo tiene que contestar las dos cosas juntas. Además, si ese turno queda vacío, el resultado espera hasta el siguiente evento. No permite cumplir «primero responde y después cuenta».

### 3. Cola de avisos

El `TaskManager` guarda los resultados terminados y entrega el primero cuando se cumplen las tres condiciones: el usuario no habla, el agente no habla y no hay respuesta pendiente, todo ello durante 700 ms seguidos. La entrega es un `TTSSpeakFrame` con el resumen ya comprobado o la interpretación del gráfico. Cuando empieza a sonar, los datos se añaden al contexto con `run_llm=False` para poder preguntar después.

- *`LLMMessagesAppendFrame(run_llm=True)`*, lo previsto al principio: el modelo volvería a redactar cifras ya comprobadas, haría falta otra llamada al LLM y, si el usuario se adelanta, el mensaje quedaría en el contexto sin haberse dicho.

La tarea pasa a «presentada» cuando empieza a sonar. Si el usuario habla antes, vuelve a la cola sin duplicar el mensaje en el contexto. Si interrumpe después, no se repite: el resultado sigue en la tarjeta y en el contexto.

La lógica es una clase sin Pipecat, como `TurnTimer`, para probarla con eventos y un reloj falso.

### 4. El subagente

Es un bucle corto contra Ollama, con el modelo de la sesión: pedir, ejecutar herramientas y repetir, con un máximo de 6 vueltas. Usar el mismo modelo evita cargar otro en memoria.

Los pasos que ve el usuario los emite el código al empezar y terminar cada herramienta, no el modelo.

Antes de entregar el resumen se comprueba que cada cifra esté en los datos de las herramientas. Si no, se usa un texto compuesto con ellos. En las pruebas hacía falta: con «9 disponibles y 5 usados», el 4B dijo que quedaban 4. Por lo mismo, los campos tienen nombres sin ambigüedad, como `dias_restantes`.

### 5. Un hueco de Ollama para la voz

Ollama se arranca con `OLLAMA_NUM_PARALLEL=2` y los subagentes comparten un semáforo de 1. Así, aunque haya tres tareas, la voz siempre tiene un hueco. Las esperas simuladas de las herramientas sí corren a la vez.

`start-dev.sh` fija el valor cuando arranca Ollama. Si ya estaba en marcha, no se reinicia: se muestra un aviso con el comando. Dos huecos usan algo más de memoria, que se mide en la tarea 1.2.

### 6. Gráficos: el código dibuja e interpreta

`create_chart(title)` usa los últimos datos consultados en la tarea. El código elige barras o líneas según los datos (el 4B llegó a pedir un pastel para comparar porcentajes) y dibuja con seaborn sobre una `Figure` sin ventana, en un hilo aparte para no cortar el audio. Se usa fondo Hielo con cobalto y violeta, legible en los dos modos de la interfaz.

La interpretación (máximo, mínimo, tendencia) se calcula de los mismos datos.

- *Modelo de visión:* leería la imagen de verdad, pero no hay ninguno instalado, ocuparía memoria junto a STT, LLM y TTS, y puede leer mal valores que ya se conocen con exactitud. Tendría sentido para imágenes ajenas, que no es el caso.

### 7. La imagen va por HTTP; los avisos, por el canal actual

Los PNG quedan en memoria y se sirven en `GET /charts/{id}.png`, con un identificador aleatorio. Se vacían al iniciar otra sesión, para que se puedan ver después de colgar. Por el canal de datos solo viaja la dirección: no está pensado para archivos grandes.

Las tareas usan `send_server_message`, igual que las métricas. Cada mensaje lleva la tarea completa, así que la interfaz solo reemplaza la tarjeta:

```json
{"type": "task", "id": "task-1", "title": "Ausentismo por departamento",
 "state": "working",
 "steps": [{"label": "Consultando ausentismo", "state": "done", "ms": 2100},
           {"label": "Analizando", "state": "running", "ms": null}],
 "summary": null, "error": null, "chart": null}
```

Estados: `queued`, `working`, `ready`, `presented`, `error`.

- *Tarjetas `ui-job-group` de Pipecat:* no contemplan «lista, espera una pausa» ni los pasos con duración.

### 8. Interfaz

```
┌──────┬───────────────────────────────┬───────────────┐
│ rail │ sesión                        │ Conversación  │
│      ├───────────────────────────────┤  Tú: …        │
│      │ ● Escuchando   ◌ 2 tareas     │  Agente: …    │
│      │        banda de Möbius        │  ┌─────────┐  │
│      ├───────────────────────────────┤  │ gráfico │  │
│      │ Tareas                        │  └─────────┘  │
│      │ ◌ Ausentismo     Trabajando   │  Operaciones  │
│      │   ✓ Consultando ausentismo 2 s│  tiene el…    │
│      │   ● Analizando                │               │
│      │ ✓ Vacantes       Presentada   │               │
│      ├───────────────────────────────┤               │
│      │ medianas · tabla              │               │
└──────┴───────────────────────────────┴───────────────┘
```

Se reutilizan `.tarjeta`, `.etiqueta` y las variables de color actuales. El anillo es CSS. En móvil, el panel va después de la banda. La lógica de textos y estados va en `src/tasks.ts`, sin DOM, como `view.ts`.

### 9. Una sola banda, dos fuentes

`onTrackStarted` también se dispara con la pista del micrófono (comprobado en el código del transporte instalado); hoy `main.ts` la descarta con `!participant?.local`. `VoiceMeter` pasará a tener dos analizadores y a leer el del agente mientras habla y el del micrófono en otro caso. El suavizado sigue siendo uno, así que el cambio no da saltos. El micrófono tendrá su propio umbral de silencio, ajustado con ruido real.

### 10. Métricas

`TurnTimer` ya ignora el audio que suena sin un turno abierto; se añade una prueba que lo fije. Para los turnos delegados se añade `delegated`, con el primer token y el primer audio del TTS vacíos, porque el aviso no pasa por el texto del LLM.

## Risks / Trade-offs

- [El 4B sube la latencia: 0,7–0,83 s para la respuesta completa, frente a 0,15–0,25 s del 1.7B] → Medir el total por turno antes y después (tareas 1.1 y 8.2). El 1.7B sigue disponible.
- [La delegación en inglés no está medida] → La tarea 3.1 exige al menos 17 de 18 en cada idioma. Si el inglés no llega, se ajustan los ejemplos y se informa antes de seguir.
- [La memoria no alcanza con dos huecos, seaborn y los modelos de voz] → Se mide en 1.2. Si falta, se reduce el contexto de cada hueco.
- [El eco del altavoz mueve la banda o parece voz del usuario] → Prioridad del agente mientras suena; se prueba con altavoces y con auriculares.
- [El usuario no deja pausas y el aviso se retrasa] → La tarjeta muestra «Lista, espera una pausa» y el resultado se puede leer.
- [El modelo dice que trabaja sin crear la tarea] → La interfaz solo muestra tareas reales; se cuenta como fallo en la prueba de delegación.

## Migration Plan

Todo es aditivo. Para volver atrás basta con marcar los LLM con `supports_tasks: false` y restaurar el 1.7B por defecto. Quien tenga Ollama abierto por su cuenta debe reiniciarlo con `OLLAMA_NUM_PARALLEL=2`; sin eso funciona, pero la voz se retrasa mientras hay tareas.

## Resultados

Medido el 24-12-2026 en el mismo equipo, con voz sintética por WebRTC en español, Whisper small, Piper y Ollama con `OLLAMA_NUM_PARALLEL=2`. Medianas en ms:

| Situación | Turnos | Primer token | Primer audio TTS | Total |
|---|---|---|---|---|
| Antes del cambio, Qwen3 1.7B | 5 | 123 | 285 | 1444 |
| Antes del cambio, Qwen3 4B | 5 | 154 | 416 | 1738 |
| Después, 4B, sin tareas en curso | 6 | 146 | 385 | 1539 |
| Después, 4B, con una tarea en curso | 6 | 208 | 401 | 1590 |

- Con una tarea en curso, el total sube un 3 % (el límite era 15 %). Son pocos turnos: sirve para descartar un retraso grande, no para comparar décimas.
- Los turnos que crean una tarea tardan más en sonar, de 1,9 a 3,2 s, porque el modelo escribe antes la llamada completa.
- Delegación con el 4B: 18 de 18 delegan y 18 de 18 no, en cada idioma; además, 6 de 6 en frases que no se usaron para ajustar las instrucciones.
- Memoria con una sesión abierta: 3,6 GB de Ollama (4B, dos huecos) y 0,5 GB del backend. El equipo ya usaba unos 7 GB de swap.
- Sesiones completas en español y en inglés: varias tareas a la vez, preguntas generales mientras trabajan, gráfico explicado en voz y pregunta posterior sobre él.

Ajustes que salieron de esas sesiones:

- El STT escribe nombres parecidos («Laura Mendes», «Carlos Ibera»): las consultas aceptan el más cercano.
- Si el subagente contesta sin consultar nada, se le insiste una vez y después la tarea queda con error.

Accesibilidad: contraste mínimo 5,2:1 en el panel (modo oscuro); pasos y gráfico accesibles con teclado; texto alternativo con la interpretación; solo se anuncian los cambios de estado, sin mover el foco; el anillo se detiene con movimiento reducido.

Eco: el usuario lo probó con altavoces y micrófono reales y no lo hubo.
