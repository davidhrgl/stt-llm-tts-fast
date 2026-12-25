#!/usr/bin/env bash
# Levanta el entorno de desarrollo: Ollama (si hace falta), la API y la interfaz.
# Uso: ./start-dev.sh            (Ctrl+C para detener todo)
#      API_PORT=8010 WEB_PORT=5180 ./start-dev.sh
#      OLLAMA_HOST=127.0.0.1:11500 ./start-dev.sh   (otro Ollama; si no responde, lo arranca)
#
# Compatible con el Bash 3.2 que trae macOS.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
PIPER_DIR="$BACKEND/models/piper"
VOICES=("es_MX-claude-high" "en_US-amy-medium")
# Ollama: OLLAMA_HOST es la variable que usa el propio `ollama serve`; la API la recibe
# como OLLAMA_URL.
export OLLAMA_HOST="${OLLAMA_HOST:-127.0.0.1:11434}"
export OLLAMA_URL="http://$OLLAMA_HOST"

export API_PORT="${API_PORT:-8000}"
export WEB_PORT="${WEB_PORT:-5173}"

PIDS=()
OLLAMA_PID=""

say() { printf '\033[1m[dev]\033[0m %s\n' "$*"; }
fail() {
  printf '\033[1;31m[dev] %s\033[0m\n' "$1" >&2
  shift
  for line in "$@"; do printf '      %s\n' "$line" >&2; done
  exit 1
}

# ------------------------------------------------------------------ requisitos

check_requirements() {
  command -v uv >/dev/null 2>&1 ||
    fail "Falta uv." "Instálalo con: curl -LsSf https://astral.sh/uv/install.sh | sh"
  command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1 ||
    fail "Falta Node.js (node y npm)." "Instálalo con: brew install node"
  command -v ollama >/dev/null 2>&1 ||
    fail "Falta Ollama." "Instálalo desde https://ollama.com o con: brew install ollama"
  command -v curl >/dev/null 2>&1 || fail "Falta curl."

  local missing=()
  for voice in "${VOICES[@]}"; do
    for ext in onnx onnx.json; do
      [[ -f "$PIPER_DIR/$voice.$ext" ]] || missing+=("$voice.$ext")
    done
  done
  if ((${#missing[@]} > 0)); then
    fail "Faltan voces de Piper en backend/models/piper/: ${missing[*]}" \
      "Descárgalas de https://huggingface.co/rhasspy/piper-voices, por ejemplo:" \
      "  mkdir -p backend/models/piper && cd backend/models/piper" \
      "  base=https://huggingface.co/rhasspy/piper-voices/resolve/main" \
      "  curl -LO \$base/es/es_MX/claude/high/es_MX-claude-high.onnx" \
      "  curl -LO \$base/es/es_MX/claude/high/es_MX-claude-high.onnx.json" \
      "  curl -LO \$base/en/en_US/amy/medium/en_US-amy-medium.onnx" \
      "  curl -LO \$base/en/en_US/amy/medium/en_US-amy-medium.onnx.json"
  fi
}

check_ports() {
  local port
  for port in "$API_PORT" "$WEB_PORT"; do
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
      fail "El puerto $port ya está en uso." \
        "Mira qué lo ocupa con: lsof -nP -iTCP:$port -sTCP:LISTEN" \
        "o usa otro: API_PORT=8010 WEB_PORT=5180 ./start-dev.sh"
    fi
  done
}

install_dependencies() {
  say "Sincronizando dependencias del backend (uv sync)…"
  (cd "$BACKEND" && uv sync --quiet)
  if [[ ! -d "$FRONTEND/node_modules" ]]; then
    say "Instalando dependencias de la interfaz (npm install)…"
    (cd "$FRONTEND" && npm install --no-fund --no-audit)
  fi
}

# ------------------------------------------------------------------ procesos

# Antepone una etiqueta a cada línea de salida.
prefix() {
  local tag="$1" line
  while IFS= read -r line || [[ -n "$line" ]]; do
    printf '%s %s\n' "$tag" "$line"
  done
}

# Detiene un proceso y todos sus descendientes (uvicorn --reload y Vite crean hijos).
kill_tree() {
  local pid="$1" child
  for child in $(pgrep -P "$pid" 2>/dev/null || true); do
    kill_tree "$child"
  done
  kill -TERM "$pid" 2>/dev/null || true
}

cleanup() {
  local status=$?
  trap - INT TERM EXIT
  if ((${#PIDS[@]} > 0)) || [[ -n "$OLLAMA_PID" ]]; then
    say "Deteniendo procesos…"
  fi
  local pid
  for pid in ${PIDS[@]+"${PIDS[@]}"}; do kill_tree "$pid"; done
  if [[ -n "$OLLAMA_PID" ]]; then
    say "Deteniendo Ollama (lo arrancó este script)."
    kill_tree "$OLLAMA_PID"
  fi
  wait 2>/dev/null || true
  exit "$status"
}

ollama_up() { curl -sf "$OLLAMA_URL/api/tags" >/dev/null 2>&1; }

ensure_ollama() {
  if ollama_up; then
    say "Ollama ya está en marcha."
    # No se puede consultar cuántas peticiones atiende a la vez: se avisa siempre.
    say "  Las tareas en segundo plano necesitan que atienda dos peticiones a la vez."
    say "  Si no lo has configurado: launchctl setenv OLLAMA_NUM_PARALLEL 2  y vuelve a abrir Ollama."
    return
  fi
  say "Ollama no responde; arrancando ollama serve…"
  # Una petición para la conversación y otra para los subagentes.
  OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-2}" ollama serve > >(prefix "[ollama]") 2>&1 &
  OLLAMA_PID=$!
  local i
  for i in $(seq 1 30); do
    ollama_up && return
    sleep 0.5
  done
  fail "Ollama no respondió en $OLLAMA_URL tras 15 s."
}

start_api() {
  (cd "$BACKEND" && exec uv run uvicorn app.main:app --reload --port "$API_PORT") \
    > >(prefix $'\033[36m[api]\033[0m') 2>&1 &
  PIDS+=($!)
  API_PID=$!
}

start_web() {
  (cd "$FRONTEND" && exec npm run dev --silent) > >(prefix $'\033[35m[web]\033[0m') 2>&1 &
  PIDS+=($!)
  WEB_PID=$!
}

wait_for_api() {
  local i
  for i in $(seq 1 120); do
    if curl -sf "http://localhost:$API_PORT/models" >/dev/null 2>&1; then
      return
    fi
    kill -0 "$API_PID" 2>/dev/null || fail "La API terminó al arrancar; revisa las líneas [api] de arriba."
    kill -0 "$WEB_PID" 2>/dev/null || fail "La interfaz terminó al arrancar; revisa las líneas [web] de arriba."
    sleep 1
  done
  fail "La API no respondió en GET /models tras 120 s."
}

# ------------------------------------------------------------------ principal

check_requirements
check_ports
install_dependencies

trap cleanup INT TERM EXIT

ensure_ollama
start_api
start_web
wait_for_api
sleep 1 # Vite falla rápido (puerto o candado): mejor detectarlo antes de anunciar nada
kill -0 "$WEB_PID" 2>/dev/null || fail "La interfaz terminó al arrancar; revisa las líneas [web] de arriba."

say "API lista en http://localhost:$API_PORT (catálogo en /models)."
say "Abre la interfaz en http://localhost:$WEB_PORT  —  Ctrl+C para detener todo."

# Bash 3.2 no tiene `wait -n`: se vigila que ambos procesos sigan vivos.
while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 1
done
fail "Un proceso terminó inesperadamente; se detiene el resto."
