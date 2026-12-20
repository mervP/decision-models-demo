# Engineering-First Video Automation Playbook

This playbook converts a technical research document (`*.md`) into a finished, **ElevenLabs-voiced 1080p YouTube (`16:9`) + Shorts/Reels (`9:16`) engineering walkthrough**—with **live local model execution**, **architecture diagram cards**, and **zero manual screen recording**.

---

## Architecture of the Playbook

```text
  Research (.md)
       │
       ▼  [Stage 1: Structured Manifest & Script Pack]
  playbook/episode_manifest.json
       ├──▶ playbook/generated/narration_script.md
       ├──▶ playbook/generated/architecture_outline.md
       └──▶ demo.py + samples/ + tests/
       │
       ▼  [Stage 2: End-to-End Automated Rendering]
  1. ElevenLabs TTS (/v1/text-to-speech/{voice_id}) ──▶ audio/scene_XX.mp3 + ffprobe durations
  2. Pillow Architecture Renderer                    ──▶ slides/scene_XX.png (864x1080)
  3. Charmbracelet VHS (live Ollama execution)       ──▶ term/scene_XX.mp4   (1056x1080)
  4. FFmpeg Audio-Locked Composite + Export          ──▶ exports/youtube_16x9.mp4 (1920x1080)
                                                         exports/shorts_reels_9x16.mp4 (1080x1920)
```

---

## Stage 1 Format (`episode_manifest.json`)

Every episode is defined by a single JSON contract (`playbook/episode_manifest.json`):
- `episode_id`, `title`, `source_research`, `repo_url`
- `voice_config`: ElevenLabs `model_id` (default `eleven_v4`), `voice_id` (default `JBFqnCBsd6RMkjVDRZzb`), `stability`, `similarity_boost`
- `scenes[]`: ordered array of engineering beats, each containing:
  - `id` (`scene_01`, `scene_02`, ...)
  - `title` & `section_tag` (e.g., `"01 // ARCHITECTURE"`)
  - `include_in_shorts` (`true` / `false` for the 9:16 cutdown)
  - `diagram`: `{ "flow": ["Input State", "Single Prefill Pass", "0 Output Tokens"], "highlight": "..." }`
  - `metrics`: key-value specs rendered on the right-hand engineering panel
  - `code_excerpt`: short Python/JSON snippet displayed on the architecture card
  - `terminal_commands`: exact live commands executed by `vhs` against local Ollama
  - `voiceover`: exact engineering narration sent to ElevenLabs (with `previous_text`/`next_text` context)

### Reusing for Future Episodes (Ep. 02, Ep. 03, ...)
1. Save your research summary in `01_Research_and_Script/<topic>_research.md`.
2. Populate a new `playbook/episode_manifest.json` following the schema above.
3. Run `./playbook/run_playbook.sh` to generate the script pack, synthesize ElevenLabs audio, run the live terminal demo, and export both MP4s.

---

## Stage 2 Prerequisites (macOS / Linux)

- **Ollama** running locally with `nemotron-3.5-decision` pulled (`./install.sh`)
- **Charmbracelet `vhs` + `ffmpeg`:** `brew install vhs ffmpeg`
- **ElevenLabs API Key:**
  ```bash
  export ELEVENLABS_API_KEY="your_elevenlabs_api_key"
  # Optional: override voice ID (defaults to George: JBFqnCBsd6RMkjVDRZzb)
  export ELEVENLABS_VOICE_ID="JBFqnCBsd6RMkjVDRZzb"
  ```

---

## Run End-to-End

```bash
# Full automated build (Stage 1 pack + ElevenLabs + VHS live terminal + 16:9 & 9:16 MP4)
./playbook/run_playbook.sh

# Fast free dry-run (uses macOS `say` or silent timing, skips ElevenLabs credits)
./playbook/run_playbook.sh --dry-run

# Re-render a single scene (e.g., refresh scene_01 TTS + VHS) while keeping other scenes cached
./playbook/run_playbook.sh --refresh-scenes scene_01

# Re-export final 16:9 and 9:16 MP4s from cached audio & VHS clips only
./playbook/run_playbook.sh --export-only
```
