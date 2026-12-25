# Tasks

## 1. Base y mediciones

- [x] 1.1 Medir la latencia actual con el 1.7B y con el 4B, cinco turnos cada uno y el mismo STT y TTS; verificar que las medianas quedan anotadas en `design.md`
- [x] 1.2 Configurar `OLLAMA_NUM_PARALLEL=2` en `start-dev.sh`, con aviso si Ollama ya estaba en marcha; verificar los dos casos y anotar en `design.md` la memoria usada con una sesión abierta
- [x] 1.3 Añadir seaborn a `backend/pyproject.toml`; verificar que `uv sync` termina, que se importa y que las pruebas actuales pasan
- [x] 1.4 Añadir `supports_tasks` al catálogo y poner el 4B por defecto en los dos idiomas; verificar con pruebas de `GET /models` y actualizar el README raíz

## 2. Herramientas de RR. HH. y gráficos

- [x] 2.1 Crear los datos ficticios y las seis consultas con su espera simulada; verificar con pruebas de cada consulta, de repetición y de datos inexistentes
- [x] 2.2 Crear el gráfico de barras y el de líneas con su interpretación en español e inglés; verificar con pruebas de máximo, mínimo, tendencia y falta de datos, y mirando una imagen de cada tipo
- [x] 2.3 Añadir `GET /charts/{id}.png` y vaciar los gráficos al iniciar otra sesión; verificar con pruebas de imagen correcta, 404 y vaciado

## 3. Subagentes

- [x] 3.1 Añadir `start_task` y las instrucciones con ejemplos en español e inglés; verificar con 18 peticiones que deben delegar y 18 que no, por idioma, con al menos 17 aciertos en cada grupo
- [x] 3.2 Crear el worker con su bucle de herramientas, los pasos, el límite de 60 s y la comprobación de cifras; verificar con pruebas de éxito, excepción, tiempo agotado y cifra ajena
- [x] 3.3 Crear el `TaskManager`: un worker por tarea, máximo de tres, un solo uso simultáneo del LLM y cierre con la sesión; verificar con pruebas de tres tareas a la vez, rechazo de la cuarta y cierre a mitad
- [x] 3.4 Enviar cada cambio de tarea a la interfaz con el formato de la decisión 7; verificar con una prueba el orden de los mensajes de una tarea completa

## 4. Avisos de voz

- [x] 4.1 Decir el aviso de inicio y el de límite alcanzado en los dos idiomas; verificar que suenan y que aparecen en la conversación
- [x] 4.2 Crear la cola de avisos con reloj inyectable; verificar con pruebas: usuario hablando, agente hablando, respuesta pendiente, dos resultados seguidos y usuario que se adelanta
- [x] 4.3 Conectar la cola al pipeline; verificar en una sesión real que un resultado que llega mientras el usuario habla se cuenta después de responderle
- [x] 4.4 Añadir `delegated` a las métricas; verificar con pruebas de turno delegado y de aviso espontáneo que no crea turno

## 5. Banda con las dos voces

- [x] 5.1 Dar a `VoiceMeter` dos fuentes con un solo suavizado; verificar con pruebas la prioridad del agente, el cambio de fuente y la calma con el micrófono silenciado
- [x] 5.2 Conectar la pista del micrófono en `main.ts` y ajustar su umbral; verificar en una sesión real con altavoces y con auriculares, en silencio y hablando, que el usuario no se oye a sí mismo

## 6. Panel de tareas

- [x] 6.1 Crear `src/tasks.ts` con estados, textos, orden y contador; verificar con pruebas de los cinco estados y de mensajes repetidos
- [x] 6.2 Añadir el panel, las tarjetas, el anillo y el contador sobre la banda; verificar los cinco estados y el panel vacío en modo claro y oscuro
- [x] 6.3 Colocar el panel en la distribución; verificar con capturas a 390, 1440, 2560×1080 y 3440×1440 px que no hay desplazamiento horizontal y que en ultrawide caben cuatro turnos
- [x] 6.4 Indicar en el selector de LLM y en el panel cuándo un modelo no admite tareas; verificar cambiando entre 1.7B y 4B

## 7. Gráficos en la conversación

- [x] 7.1 Añadir la tarjeta de gráfico y `/charts` al proxy de Vite; verificar que aparece cuando el agente empieza a contarlo, que el enlace la abre completa y que sin imagen queda el texto
- [x] 7.2 Revisar la accesibilidad del panel y los gráficos: teclado, texto alternativo, contraste, anuncios y movimiento reducido; verificar con una lista de comprobaciones y su resultado
- [x] 7.3 Documentar en `frontend/README.md` el panel, los gráficos y la banda; verificar que coincide con lo que se ve

## 8. Comprobación final

- [x] 8.1 Hacer una sesión real en español y otra en inglés: dos tareas a la vez, una pregunta general mientras trabajan, un gráfico explicado en voz y una pregunta posterior sobre él; verificar cada paso contra las specs
- [x] 8.2 Comparar la latencia con y sin tareas en curso, cinco turnos cada una; verificar que la mediana total no sube más de un 15 % y anotar los datos junto a los de 1.1
- [x] 8.3 Ejecutar las pruebas del backend, `npm test`, `npm run build` y `openspec validate add-background-subagents --strict`; verificar que todo pasa
