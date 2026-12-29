# Interfaz web: stt-llm-tts-fast

Consola de pruebas en el navegador (Vite + TypeScript, sin framework). Elige idioma y modelos, abre una sesión de voz por WebRTC con el backend y muestra la conversación, las tareas en segundo plano, una banda que se mueve con las dos voces y la latencia de cada turno.

> Para levantar backend e interfaz juntos usa `./start-dev.sh` en la raíz del repositorio. Esta guía es para la interfaz por separado.

## Requisitos

- Node 20 o superior con npm.
- El backend en marcha (ver [`../backend/README.md`](../backend/README.md)), por defecto en el puerto 8000.
- Un navegador con micrófono (Chrome, Safari o Firefox). En `localhost` no hace falta HTTPS.

## Instalar y arrancar

```bash
npm install
```

```bash
npm run dev
```

Abre <http://localhost:5173>. Vite reenvía `/models`, `/session` y `/charts` al backend, así que no hay problemas de CORS.

| Variable | Por defecto | Para qué |
|---|---|---|
| `API_PORT` | `8000` | Puerto del backend al que apunta el *proxy* |
| `WEB_PORT` | `5173` | Puerto de la interfaz |

```bash
API_PORT=8010 WEB_PORT=5180 npm run dev
```

## Uso

1. Elige el idioma (español por defecto). Los modelos que no admiten ese idioma o no están disponibles aparecen deshabilitados con el motivo.
2. Pulsa **Iniciar conversación** y permite el micrófono. La primera vez tarda unos segundos mientras el backend carga y calienta los modelos.
3. Habla cuando el estado diga **Lista**. Idioma y modelos quedan bloqueados durante la sesión; para cambiarlos, pulsa **Terminar** y empieza otra.

4. El botón redondo del micrófono lo silencia y lo reactiva. Solo funciona con la sesión lista y cada sesión empieza con el micrófono activo. Si lo silencias a mitad de una frase, el agente responde a lo que ya habías dicho.

### Conversación como dictado

El texto se escribe mientras se habla ([`src/dictation.ts`](src/dictation.ts)):

- **Lo que dices:** aparece durante la frase con los STT rápidos y se corrige al llegar la transcripción definitiva. Con Whisper, y con una voz clonada junto a un STT de MLX, se ve «Escuchando…» y el texto se escribe al terminar. Bajo el selector de STT se indica cuál es el caso.
- **Lo que dice el agente:** avanza al ritmo estimado de su voz y se ajusta al terminar de sonar cada frase. Si lo interrumpes, queda solo lo que alcanzó a decir.
- Si subes a releer, la lista no se mueve. Los lectores de pantalla anuncian cada mensaje completo, una vez. Con movimiento reducido el texto no se anima.

### Clonación

La barra lateral tiene dos módulos: **Voz** (`#voz`), la conversación, y **Clonación** (`#clonacion`). Cambiar de uno a otro no corta la conversación, pero mientras dura no se puede generar audio.

- **Modelo de clonación:** se elige al clonar y se cambia al editar la voz. Hoy solo está Qwen3-TTS 0.6B; los que se añadan al catálogo del backend aparecen solos.
- **Clonar una voz:** graba leyendo uno de los cuatro textos propuestos (se para solo a los 30 s) o sube archivos. Cada audio queda en una lista: puedes escucharlo, corregir su texto, eliminarlo y elegir si forma parte de la voz, hasta 50 segundos en total. La lista se conserva al crear la voz, para probar otra combinación, y se pierde al recargar. Si dejas vacío el texto de un audio, se transcribe solo y se abre para que lo corrijas. Pide un nombre y confirmar que tienes permiso.
- **Generar audio:** con tus voces clonadas o con las del catálogo (Piper, Kokoro y Supertonic), hasta 1000 caracteres. Solo se pueden elegir los idiomas que habla la voz. Antes de generar se ve cuánto tardará y, mientras tanto, una barra con lo que falta. Es una estimación que se ajusta con cada audio ([`src/speech-progress.ts`](src/speech-progress.ts)). Los resultados se escuchan y descargan en WAV; se pierden al recargar la página.
- **Biblioteca de voces:** las que has clonado. En cada una puedes escuchar el fragmento original, generar audio, usarla en la conversación, editarla y borrarla. **Usar en conversación** abre «Voz» con esa voz como TTS.

El código está en [`src/cloning.ts`](src/cloning.ts) (pantalla), [`src/voices.ts`](src/voices.ts) (API y reglas) y [`src/modules.ts`](src/modules.ts) (navegación).

### Tareas

Cuando pides datos de Recursos Humanos, el agente crea una tarea y sigue conversando. El panel **Tareas** muestra una tarjeta por tarea, la más reciente primero, con sus pasos y lo que tardó cada uno:

| Estado | Significado |
|---|---|
| **En cola** / **Trabajando** (anillo girando) | El subagente aún no ha terminado |
| **Lista, espera una pausa** | Terminó; el agente lo contará cuando nadie hable |
| **Presentada** | El agente ya empezó a contarlo |
| **Con error** | No se pudo completar; la tarjeta dice por qué |
| **Detenida** | La sesión terminó antes que la tarea |

Sobre la banda, un contador dice cuántas están en curso. Si la tarea tiene un gráfico, aparece en la conversación cuando el agente empieza a explicarlo; púlsalo para verlo completo. Los gráficos se conservan hasta que inicias otra sesión.

Solo funciona con un LLM que admita tareas (Qwen3 4B). Con otro, el selector y el panel lo indican.

### Latencia

Las tarjetas muestran la mediana de los turnos completos de la sesión.

Las gráficas ([`src/latency-chart.ts`](src/latency-chart.ts)) añaden una barra por turno y conservan los últimos 20. La línea discontinua es el objetivo de cada medida; las barras que lo superan van en violeta y rayadas. Con el puntero o las flechas del teclado se ve la diferencia de cada turno.

| Medida | Objetivo |
|---|---|
| Fin de turno | 350 ms |
| STT | 350 ms |
| LLM 1er token | 150 ms |
| TTS 1er audio | 300 ms |
| Total | 800 ms (fin de turno y STT ocurren a la vez) |

Los objetivos están en `GOALS`, en [`src/catalog.ts`](src/catalog.ts). La tabla detalla cada turno, con el más reciente arriba. Al desplazarla, la cabecera y la mediana quedan fijas. Junto al total hay una etiqueta:

| Etiqueta | Significado |
|---|---|
| **En meta** (lima) | Total de 800 ms o menos |
| **Sobre meta** (violeta) | Total de más de 800 ms |
| **Incompleto** (solo borde) | Sin total, por ejemplo si interrumpiste antes de oír la respuesta. No cuenta para la mediana |

Las medidas están definidas en el README del backend.

### Difuminado de lo antiguo

En la conversación, las tareas y la tabla de latencia, lo más antiguo se desenfoca y se desvanece hacia su borde. Al desplazarte se ve nítido. La zona y la intensidad están al principio de [`src/fade.ts`](src/fade.ts).

### La banda

Sigue a quien habla: al agente mientras suena y, si calla, a ti. El volumen le da fuerza y el tono cambia su forma (cinta lisa con los graves, costillas con los medios y púas con los agudos). Se pone verde mientras hablas; con el agente y en silencio conserva sus colores. Tu voz solo se mide, no se reproduce. Con el micrófono silenciado no se mueve. Atenuada significa que no hay sesión lista. El texto de arriba dice qué pasa: «Escuchando», «Agente hablando», «Micrófono silenciado»…

Necesita WebGL2; sin él, el resto de la página funciona igual. Si el sistema pide reducir el movimiento, se dibuja quieta, aunque también se pone verde.

### Modo claro y oscuro

La página sigue la preferencia del sistema hasta que pulses el botón de la cabecera. Desde entonces recuerda tu elección en ese navegador.

El menú desplegable con el estilo de la marca aparece en los navegadores que admiten `appearance: base-select` (Chrome, por ejemplo). En los demás se ve el del sistema, con las mismas opciones.

## Sin internet

La interfaz no descarga nada de fuera: el transporte usa `WavMediaManager`, y el micrófono se toma con `getUserMedia` del navegador. El media manager por defecto del cliente de Pipecat (`DailyMediaManager`) baja código de los servidores de Daily al conectar, por eso no se usa. La tipografía y los iconos también se sirven desde aquí.

## Pruebas

```bash
npm test
```

```bash
npm run typecheck
```

Las pruebas cubren la lógica sin DOM: catálogo, mediana y objetivos ([`src/catalog.ts`](src/catalog.ts)), dictado ([`src/dictation.ts`](src/dictation.ts)), gráficas de latencia ([`src/latency-chart.ts`](src/latency-chart.ts)), textos de estado y etiquetas ([`src/view.ts`](src/view.ts)), elección del modo ([`src/theme.ts`](src/theme.ts)), tareas ([`src/tasks.ts`](src/tasks.ts)), voces clonadas ([`src/voices.ts`](src/voices.ts)), análisis de la voz ([`src/voice-level.ts`](src/voice-level.ts)), difuminado ([`src/fade.ts`](src/fade.ts)) y tiempo estimado al generar audio ([`src/speech-progress.ts`](src/speech-progress.ts)).

## Coste de la banda

La banda usa la GPU, que comparte con los modelos. Medido el 24-12-2026 en Chrome sin ventana, en una misma sesión y alternando turnos con la banda activa y parada (Whisper small, Qwen3 1.7B y Piper en español, seis turnos de cada tipo, misma frase sintetizada):

| Banda | Mediana del total |
|---|---|
| Activa | 1258 ms |
| Parada | 1251 ms |

La diferencia es de un 0,6 %. La banda va a 60 fps a 1440×900 (densidad 2) y a 3440×1440 (densidad 1), sin sesión abierta.

## Diseño y licencias

El diseño viene de la maqueta v4 de [`../design/stitch/`](../design/stitch/). La banda ([`src/mobius.ts`](src/mobius.ts)) usa sus mismos shaders.

| Recurso | Licencia |
|---|---|
| IBM Plex Mono (`@fontsource/ibm-plex-mono`) | OFL-1.1 |
| Material Symbols Outlined (siete iconos SVG en `index.html`) | Apache-2.0 |
