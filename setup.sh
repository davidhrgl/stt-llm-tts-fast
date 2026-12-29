#!/usr/bin/env bash
# Prepara el proyecto desde cero: comprueba los requisitos, instala las dependencias
# y pregunta qué modelos descargar. Se puede repetir para añadir modelos.
# Uso: ./setup.sh
#      ./setup.sh --only whisper-small qwen3-4b piper-es   (sin preguntar)
#      ./setup.sh --list                                   (qué hay y qué falta)
#
# Compatible con el Bash 3.2 que trae macOS.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export OLLAMA_HOST="${OLLAMA_HOST:-127.0.0.1:11434}"
export OLLAMA_URL="http://$OLLAMA_HOST"
OLLAMA_PID=""

say() { printf '\033[1m[setup]\033[0m %s\n' "$*"; }

check_requirements() {
  local missing=()
  command -v uv >/dev/null 2>&1 ||
    missing+=("uv:      brew install uv      (o https://docs.astral.sh/uv/)")
  command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1 ||
    missing+=("Node.js: brew install node    (o https://nodejs.org)")
  command -v ollama >/dev/null 2>&1 ||
    missing+=("Ollama:  brew install ollama  (o https://ollama.com)")
  command -v curl >/dev/null 2>&1 || missing+=("curl")
  if ((${#missing[@]} > 0)); then
    say "Instala lo que falta y vuelve a ejecutar ./setup.sh:"
    printf '  - %s\n' "${missing[@]}"
    exit 1
  fi
}

ollama_up() { curl -sf "$OLLAMA_URL/api/tags" >/dev/null 2>&1; }

# Ollama tiene que responder para saber qué modelos hay y para descargar los que falten.
ensure_ollama() {
  ollama_up && return
  say "Arrancando Ollama mientras dura la instalación…"
  ollama serve >/dev/null 2>&1 &
  OLLAMA_PID=$!
  local i
  for i in $(seq 1 30); do
    ollama_up && return
    sleep 0.5
  done
  say "Ollama no responde en $OLLAMA_URL: los modelos de lenguaje no se podrán descargar."
}

cleanup() {
  [[ -z "$OLLAMA_PID" ]] || kill "$OLLAMA_PID" 2>/dev/null || true
}
trap cleanup EXIT

check_requirements

say "Instalando dependencias del backend…"
(cd "$ROOT/backend" && uv sync)
say "Instalando dependencias de la interfaz…"
(cd "$ROOT/frontend" && npm install --no-fund --no-audit)

ensure_ollama
(cd "$ROOT/backend" && uv run --no-sync python -m scripts.download_models "$@")

say "Listo. Arranca la aplicación con ./start-dev.sh"
