#!/usr/bin/env bash
set -euo pipefail

# Installer for Decision Models Local Demo (NVIDIA Nemotron 3.5 Decision 8B via Ollama)
# Usage:
#   ./install.sh                  # Install deps, pull nemotron-3.5-decision, set up .venv
#   ./install.sh --with-baseline  # Also pull a small generative model (llama3.2:3b) for speed comparison

MODEL_NAME="${NEMOTRON_MODEL:-nemotron-3.5-decision}"
BASELINE_MODEL="${BASELINE_GEN_MODEL:-llama3.2:3b}"
WITH_BASELINE=false

for arg in "$@"; do
  case "$arg" in
    --with-baseline) WITH_BASELINE=true ;;
    -h|--help)
      echo "Usage: $0 [--with-baseline]"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

echo "==> [1/5] Checking OS and Python..."
OS="$(uname -s)"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required (Python 3.10+)." >&2
  exit 1
fi
python3 - <<'PY'
import sys
assert sys.version_info >= (3, 10), f"Python 3.10+ required, found {sys.version}"
print(f"    Python OK: {sys.version.split()[0]}")
PY

echo "==> [2/5] Checking Ollama installation..."
if ! command -v ollama >/dev/null 2>&1; then
  if [ "$OS" = "Darwin" ]; then
    if command -v brew >/dev/null 2>&1; then
      echo "    Installing Ollama via Homebrew..."
      brew install ollama
    else
      echo "Ollama not found. Install from https://ollama.com/download or install Homebrew first." >&2
      exit 1
    fi
  elif [ "$OS" = "Linux" ]; then
    echo "    Installing Ollama via official installer..."
    curl -fsSL https://ollama.com/install.sh | sh
  else
    echo "Unsupported OS '$OS'. Install Ollama manually from https://ollama.com/download." >&2
    exit 1
  fi
else
  echo "    Ollama OK: $(ollama --version 2>/dev/null || echo 'installed')"
fi

echo "==> [3/5] Ensuring Ollama server is running..."
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "    Starting 'ollama serve' in background..."
  nohup ollama serve >/tmp/ollama-decision-demo.log 2>&1 &
  for i in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      break
    fi
    sleep 1
  done
fi

if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Error: Ollama server did not respond on http://127.0.0.1:11434." >&2
  exit 1
fi
echo "    Ollama API reachable at http://127.0.0.1:11434"

echo "==> [4/5] Pulling local decision model: $MODEL_NAME (~7.2 GB)..."
ollama pull "$MODEL_NAME"

if [ "$WITH_BASELINE" = true ]; then
  echo "    Pulling generative baseline model for speed comparison: $BASELINE_MODEL..."
  ollama pull "$BASELINE_MODEL"
fi

echo "==> [5/5] Setting up Python virtual environment (.venv)..."
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip -q
pip install -r requirements.txt -q

echo ""
echo "Setup complete!"
echo "Next steps:"
echo "  source .venv/bin/activate"
echo "  python3 demo.py --all"
echo "  pytest -m 'not live'   # Run offline unit tests"
echo "  pytest -m live         # Run live integration tests against Ollama"
