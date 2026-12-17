# Interfaz web: stt-llm-tts-fast

Consola de pruebas en el navegador (Vite + TypeScript, sin framework). Elige idioma y modelos, abre una sesión de voz por WebRTC con el backend y muestra la conversación y la latencia de cada turno.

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

Abre <http://localhost:5173>. Vite reenvía `/models` y `/session` al backend, así que no hay problemas de CORS.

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

La tabla de latencia marca en verde los turnos ≤ 800 ms, en rojo los que pasan de 800 ms y en gris los incompletos (por ejemplo, si interrumpiste antes de oír la respuesta). La última fila es la mediana de los turnos completos. Las medidas están definidas en el README del backend.

## Sin internet

La interfaz no descarga nada de fuera: el transporte usa `WavMediaManager`, y el micrófono se toma con `getUserMedia` del navegador. El media manager por defecto del cliente de Pipecat (`DailyMediaManager`) baja código de los servidores de Daily al conectar, por eso no se usa.

## Pruebas

```bash
npm test
```

```bash
npm run typecheck
```

Las pruebas cubren la lógica sin DOM de [`src/catalog.ts`](src/catalog.ts): filtrado por idioma, selección por defecto, mediana y meta de 800 ms.
