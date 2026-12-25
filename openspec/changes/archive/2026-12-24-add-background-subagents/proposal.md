# Proposal

## Why

Hoy el agente solo puede contestar con lo que el modelo sabe en ese instante: no consulta datos ni hace trabajos que tarden. Se quiere que delegue esos trabajos en subagentes sin dejar de conversar, y que el usuario oiga y vea qué se está haciendo y qué resultado dio.

## What Changes

- **Subagentes en segundo plano.** Cuando el agente principal decide que una petición necesita trabajo, crea un subagente para ella. Puede haber hasta tres a la vez y la conversación sigue mientras trabajan.
- **Aviso al empezar.** El agente lo dice en voz y la interfaz muestra la tarea con su ciclo de trabajo.
- **Aviso al terminar, sin interrumpir.** El resultado espera a que nadie esté hablando; entonces el agente lo cuenta. Si terminan varias tareas, las cuenta de una en una.
- **Herramientas de prueba de Recursos Humanos**, con datos ficticios: plantilla, ausentismo, rotación, vacaciones, vacantes y nómina. Simulan el tiempo de consulta y de análisis.
- **Gráficos.** Una herramienta más crea una imagen estadística con seaborn. La imagen llega a la conversación junto con su interpretación, y el agente la explica en voz.
- **Componentes nuevos en la interfaz:**

  | Componente | Dónde | Qué muestra |
  |---|---|---|
  | Contador de tareas | Sobre la banda, junto al aviso de voz | «2 tareas en curso», con un anillo que gira |
  | Panel «Tareas» | Debajo de la banda | Una tarjeta por subagente |
  | Tarjeta de tarea | En el panel | Título, estado, anillo de ciclo, pasos con su duración y resultado |
  | Tarjeta de gráfico | En la conversación | Imagen, título, interpretación y enlace para ampliarla |

- **La banda de Möbius se mueve también con la voz del usuario**, no solo con la del agente.
- **Cambia el LLM por defecto:** de Qwen3 1.7B a Qwen3 4B. En las pruebas, el 1.7B no delegó nunca (0 de 18) y el 4B acertó 18 de 18. El 1.7B se conserva para comparar latencia, marcado como «sin tareas».

Fuera de alcance:

- Conectar con sistemas reales de RR. HH., Kafka, webhooks, Redis u otros servicios externos.
- Guardar tareas o gráficos después de cerrar el backend, o continuar tareas de una sesión terminada.
- Cancelar o modificar una tarea en marcha, por voz o con un botón.
- Interpretar la imagen con un modelo de visión: la interpretación sale de los mismos datos con los que se dibuja (decisión 6 del diseño).
- Permisos o control de acceso a los datos: son ficticios.
- Cambiar los colores o la forma de la banda según quién habla.

## Capabilities

### New Capabilities

- `background-tasks`: cuándo se crea un subagente, cómo se avisa de su inicio, su avance y su final, y qué pasa con fallos, límites y cierre de sesión.
- `hr-demo-tools`: herramientas simuladas de Recursos Humanos que usan los subagentes.
- `chart-generation`: creación, entrega e interpretación de gráficos estadísticos.

### Modified Capabilities

- `web-console`: panel y contador de tareas, tarjeta de gráfico, distribución con la sección nueva y banda que reacciona a las dos voces.
- `latency-metrics`: cómo se miden los turnos que delegan, y que los avisos espontáneos no cuentan como turnos.
- `model-catalog`: cada LLM indica si puede delegar tareas, y el LLM por defecto debe poder.

## Impact

- **Backend:** módulos nuevos para tareas, herramientas de RR. HH. y gráficos; cambios en `pipeline.py`, `session.py`, `registry.py`, `metrics.py` y `main.py`.
- **API:** `GET /charts/{id}.png` nuevo; `GET /models` añade un campo. No se rompe nada de lo actual.
- **Frontend:** módulo nuevo para tareas; cambios en `index.html`, `style.css`, `main.ts`, `voice-level.ts` y el proxy de Vite.
- **Dependencias:** seaborn (BSD-3-Clause), que trae matplotlib y pandas.
- **Ollama:** necesita atender dos peticiones a la vez (`OLLAMA_NUM_PARALLEL=2`). `start-dev.sh` lo configura si arranca Ollama; si ya estaba en marcha, hay que reiniciarlo con ese valor.
- **Latencia:** el 4B responde más lento que el 1.7B, así que el total por turno subirá. Se mide antes y después.
- **Documentación:** README raíz y `frontend/README.md`.
