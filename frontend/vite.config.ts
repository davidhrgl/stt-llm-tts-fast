import { defineConfig } from "vite";

// El backend corre aparte; el proxy evita CORS en desarrollo.
const apiPort = process.env.API_PORT ?? "8000";
const webPort = Number(process.env.WEB_PORT ?? "5173");
const target = `http://localhost:${apiPort}`;

export default defineConfig({
  server: {
    port: webPort,
    strictPort: true,
    proxy: {
      "/models": target,
      "/session": target,
      "/charts": target,
      "/voices": target,
      "/speech": target,
    },
  },
});
