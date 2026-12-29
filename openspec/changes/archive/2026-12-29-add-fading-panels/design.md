# Design

## Decisions

- **El desenfoque se aplica a cada elemento**, según su distancia al borde. La primera versión usaba una capa con `backdrop-filter`: sobre fondos translúcidos pinta el contenido dos veces y dejaba un corte visible.
- **Un mensaje largo se desenfoca cuando su final entra en la zona.** Antes solo se desvanece por arriba, para que se siga leyendo.
- **El efecto depende de lo que quede oculto.** Si todo cabe, o al llegar al final, no hay difuminado.
- **La tabla usa `display: grid` con `subgrid`**, para que solo se desplacen los turnos y las columnas sigan alineadas con la cabecera y la mediana. Los roles de tabla se escriben en el HTML porque algún navegador los pierde con `grid`.
- **El verde exige dos señales:** que el backend detecte voz y que llegue sonido. Así no se enciende con ruido ni con el micrófono abierto en silencio.
- **El agente conserva los colores de siempre.** Se probó en morado y al usuario no le gustó.
