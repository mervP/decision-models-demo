#!/usr/bin/env bash
set -euo pipefail

# One-command End-to-End Video Automation Playbook
# Usage:
#   export ELEVENLABS_API_KEY="your_key"
#   ./playbook/run_playbook.sh             # Full build with ElevenLabs voiceover
#   ./playbook/run_playbook.sh --dry-run   # Free local build using macOS `say` (or silent on Linux)
#   ./playbook/run_playbook.sh --refresh-scenes scene_01  # Re-render only specific scene(s) & re-export

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

DRY_RUN=false
EXPORT_ONLY=false
STAGE2_ARGS=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --dry-run) DRY_RUN=true; shift ;;
    --export-only) EXPORT_ONLY=true; shift ;;
    --force-tts) STAGE2_ARGS+=("$1"); shift ;;
    --refresh-scenes)
      STAGE2_ARGS+=("$1")
      shift
      while [ "$#" -gt 0 ] && [[ "$1" != --* ]]; do
        STAGE2_ARGS+=("$1")
        shift
      done
      ;;
    -h|--help)
      echo "Usage: $0 [--dry-run] [--export-only] [--force-tts] [--refresh-scenes scene_01 ...]"
      exit 0
      ;;
    *)
      echo "Unknown flag: $1" >&2
      exit 1
      ;;
  esac
done

if [ -f ".venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

if [ "$EXPORT_ONLY" = true ]; then
  echo "==> [Export Only] Re-compositing cached audio, slides & VHS terminal clips..."
  python3 playbook/stage2_render_video.py --export-only
  echo ""
  echo "Playbook complete! Exports ready:"
  ls -lh playbook/exports/*.mp4
  exit 0
fi

echo "==> [Check] Verifying ffmpeg, ffprobe, vhs, and Ollama..."
for cmd in ffmpeg ffprobe vhs ollama; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Missing '$cmd'. On macOS run: brew install vhs ffmpeg ollama" >&2
    exit 1
  fi
done

if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  echo "Ollama is not running on 127.0.0.1:11434. Start it with: ollama serve" >&2
  exit 1
fi

echo "==> [Warmup] Preloading nemotron-3.5-decision into Ollama memory..."
curl -fsS http://127.0.0.1:11434/v1/systemone \
  -H "Content-Type: application/json" \
  -d '{"model":"nemotron-3.5-decision","state":"warmup","questions":{"ok":{"type":"noul","instructions":"Is this warmup?"}}}' >/dev/null 2>&1 || true

echo "==> [Stage 1] Generating narration script, architecture outline & TTS payloads..."
python3 playbook/stage1_generate_pack.py

TTS_MODE="elevenlabs"
if [ "$DRY_RUN" = true ]; then
  if [ "$(uname -s)" = "Darwin" ]; then
    TTS_MODE="say"
  else
    TTS_MODE="silent"
  fi
elif [ -z "${ELEVENLABS_API_KEY:-}" ]; then
  echo "Error: ELEVENLABS_API_KEY is unset. Export it or run with --dry-run." >&2
  exit 1
fi

echo "==> [Stage 2] Synthesizing voiceover ($TTS_MODE), rendering slides + live VHS terminal + exporting MP4s..."
python3 playbook/stage2_render_video.py --tts "$TTS_MODE" ${STAGE2_ARGS[@]+"${STAGE2_ARGS[@]}"}

echo ""
echo "Playbook complete! Exports ready:"
ls -lh playbook/exports/*.mp4
