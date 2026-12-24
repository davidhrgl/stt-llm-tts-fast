# Proposal

## Why

La interfaz actual cumple su función, pero es una consola genérica: no refleja la marca ollinmind, no da ninguna señal visual de la voz y se queda estrecha en monitores anchos. En la sesión de Stitch se diseñó y aprobó una interfaz nueva (la «v4»); este cambio la lleva al frontend real, con datos y audio reales.

## Referencia visual

La fuente de verdad es la maqueta v4, guardada en el repositorio en `design/stitch/` (`v4.html`, `estilos.css`, `mobius.js`, `sesion.js`) y publicada en el proyecto de Stitch [ollinmind · Banco de voz](https://stitch.withgoogle.com/projects/14028902201375531615). Las capturas de esa sesión y la guía de marca están en [`references/`](references/):

| Imagen | Qué fija |
|---|---|
| [v4-oscuro.png](references/v4-oscuro.png) | Modo oscuro con sesión activa, 1440 px; banda en graves |
| [v4-claro.png](references/v4-claro.png) | Modo claro con sesión activa, 1440 px |
| [v4-claro-sin-sesion.png](references/v4-claro-sin-sesion.png) | Sin sesión: selectores libres, banda atenuada, micrófono desactivado |
| [v4-oscuro-ultrawide.png](references/v4-oscuro-ultrawide.png) | 2560 px: banda a la izquierda y métricas al lado; banda en medios |
| [v4-claro-ultrawide.png](references/v4-claro-ultrawide.png) | 3440 px; banda en agudos |
| [marca-guia.png](references/marca-guia.png) | Guía de marca: logotipo, paleta, combinaciones y tipografía |
| [marca-componentes-ui.png](references/marca-componentes-ui.png) | Componentes de la Variante E en modo claro y oscuro |

![Modo oscuro](references/v4-oscuro.png)

![Modo claro](references/v4-claro.png)

Si la maqueta y la guía de marca difieren, manda la maqueta, porque es la versión aprobada.

## What Changes

- **Distribución nueva:** barra lateral con el símbolo y «Voz», cabecera con el estado y el cambio de modo, contenido en el centro y panel de conversación a la derecha. Se adapta de móvil a ultrawide.
- **Identidad ollinmind:** Midnight Navy, Lime Glow y Electric Violet, IBM Plex Mono, superficies translúcidas con blur y fugas de luz discretas de fondo.
- **Modo claro y oscuro** con botón; la primera vez sigue la preferencia del sistema y después recuerda la elección.
- **Banda de Möbius** que se mueve con la voz del agente: cinta lisa en graves, costillas en medios y púas en agudos, vista tras un cristal acanalado.
- **Botón de micrófono** sobre la banda, que solo se habilita con la sesión lista y permite silenciarse sin terminar la sesión.
- **Medianas en tarjetas**, con el total destacado frente a la meta de 800 ms. La tabla por turno se conserva y marca cada turno con «En meta», «Sobre meta» o «Incompleto».
- **Se conservan** todos los componentes actuales: idioma, STT, LLM y TTS con su licencia, iniciar/terminar, estado, errores, conversación, combinación en uso y tabla de latencia.
- **Tipografía e iconos incluidos en la aplicación.** La maqueta los carga de Google; la interfaz real no debe pedir nada fuera de la máquina.

Fuera de alcance:

- Cambios en el backend, la API, el catálogo, las métricas o los modelos por defecto.
- Secciones nuevas en la barra lateral: solo «Voz», como en la maqueta.
- Etiquetas de graves, medios y agudos o rangos en Hz: se quitaron de la maqueta a petición del usuario.
- Que la banda se mueva con la voz del usuario: solo sigue a la del agente.
- Volver a generar o editar las pantallas en Stitch.
- Traducir la interfaz: los textos siguen en español.

## Capabilities

### New Capabilities

Ninguna.

### Modified Capabilities

- `web-console`: se añaden la identidad visual con modo claro y oscuro, la distribución adaptable, la banda que reacciona a la voz, el aviso de voz, el silenciado del micrófono, el funcionamiento sin recursos externos y la accesibilidad. Cambian la tabla de latencia (etiquetas de texto) y el resumen (tarjetas con la meta).

## Impact

- **Frontend:** `index.html`, `src/style.css` y `src/main.ts` se rehacen; módulos nuevos para el tema, la banda y el análisis de audio. `src/catalog.ts` conserva su lógica.
- **Dependencias:** `@fontsource/ibm-plex-mono` (OFL-1.1) y seis iconos de Material Symbols (Apache-2.0) como SVG dentro del proyecto.
- **Backend y API:** sin cambios.
- **Navegadores:** la banda necesita WebGL2; sin él, el resto funciona igual. El menú desplegable con el estilo de la marca solo se ve en navegadores que permiten personalizarlo.
- **Repositorio:** `design/stitch/` todavía no está en git y debe entrar junto con este cambio.
- **Documentación:** `frontend/README.md` y README raíz.
