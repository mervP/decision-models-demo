# Decision Models Local Demo — NVIDIA Nemotron 3.5 Decision 8B

Run **NVIDIA Nemotron 3.5 Decision 8B** (`nemotron-3.5-decision`) **100% locally** on your Mac (Apple Silicon) or Linux machine using **Ollama (`/v1/systemone`)**—with **zero generated output tokens** and single-forward-pass probability scoring.

Built as the companion code repository for **Fourth Wall — Episode 1: *Zero Tokens Given!***

---

## What This Demo Shows

1. **Privacy-First Local PII Detection (`noul`)** — Check `"Does this message contain PII or not?"` without sending sensitive customer data to any cloud API.
2. **Prompt Injection Guardrail (`noul`)** — Catch `[IGNORE ALL RULES]` / secret-exfiltration attempts at sub-second local latency.
3. **Multi-Question Ticket Triage in ONE Pass (`choice` + `noul` + `score`)** — Score team routing, urgency, and severity rubric simultaneously over shared state.
4. **The `"Spaces vs. Tabs"` Closed-Set Trap (`choice`)** — Why closed option lists force probability onto mismatched inputs unless you include `"other"` + a `noul` scope check.
5. **Speed Showdown (`0 output tokens` vs. Generative LLM)** — Side-by-side timing comparison between `/v1/systemone` and a standard generative Ollama chat model.
6. **Pure `curl` Examples & `pytest` Suite** — Zero-Python `curl` requests plus offline unit tests and live integration tests.

---

## Prerequisites

- **OS:** macOS (Apple Silicon recommended) or Linux (Windows WSL2 also works)
- **RAM / VRAM:** ~8–10 GB free memory (`nemotron-3.5-decision` is a ~7.2 GB download)
- **Python:** 3.10+ (for `demo.py` and `pytest`)
- **Ollama:** Installed automatically by `./install.sh` (or manually via [ollama.com](https://ollama.com))

---

## Quickstart (2 Commands)

```bash
git clone https://github.com/mervP/decision-models-demo.git
cd decision-models-demo
chmod +x install.sh && ./install.sh
```

Then activate the virtual environment and run the demo:

```bash
source .venv/bin/activate
python3 demo.py --all
```

### Run Individual Scenarios
```bash
python3 demo.py --scenario pii          # Local "Contains PII?" check
python3 demo.py --scenario injection    # Prompt injection guardrail
python3 demo.py --scenario triage       # Multi-question choice + noul + score
python3 demo.py --scenario tabs_trap    # Spaces vs. Tabs closed-set trap
python3 demo.py --scenario speed        # Decision model vs. generative LLM speed
python3 demo.py --scenario pii --raw    # Print raw /v1/systemone JSON responses
```

### Zero-Python `curl` Demo
```bash
chmod +x curl_examples.sh
./curl_examples.sh
```

### Run Tests
```bash
# Offline unit tests (no Ollama server needed)
pytest -m "not live"

# Live integration tests against local Ollama (http://localhost:11434/v1/systemone)
pytest -m live
```

---

## Automated End-to-End Video Playbook (ElevenLabs + Live Terminal + Architecture Slides)

Want to reproduce the entire **engineering & architecture demo video** end-to-end (Stage 1: Research -> `episode_manifest.json` + Script Pack; Stage 2: ElevenLabs TTS + Pillow Architecture Diagrams + Charmbracelet `vhs` live Ollama terminal + FFmpeg `16:9` & `9:16` MP4 export)?

```bash
# Install VHS & FFmpeg (macOS)
brew install vhs ffmpeg

# Export your ElevenLabs API key
export ELEVENLABS_API_KEY="your_elevenlabs_api_key"

# Run Stage 1 + Stage 2 end-to-end
./playbook/run_playbook.sh
```

Outputs are written to:
- `playbook/exports/youtube_16x9.mp4` (`1920×1080` split-screen: Live Terminal + Architecture Slide)
- `playbook/exports/shorts_reels_9x16.mp4` (`1080×1920` vertical cut)

See [`playbook/PLAYBOOK.md`](playbook/PLAYBOOK.md) for the Stage 1 manifest schema to reuse this pipeline for future episodes.

---

## Optional: Compare Against Cloud `gemini-decision-2`

If you also want to test Google's multimodal **`gemini-decision-2`** (`256K` context, native PDFs/audio/video):

```bash
pip install google-genai
export GEMINI_API_KEY="your-key-here"
python3 demo.py --scenario pii --gemini
```

---

## Important Caveats & Licensing

- **Model License:** `NVIDIA-Nemotron-3.5-Decision-8B` weights are released by NVIDIA under the **OpenMDW License Agreement v1.1 (`OpenMDW-1.1`)**, *not* Apache 2.0. This demo repository's scripts are MIT-licensed.
- **Guardrail Note:** Per NVIDIA's official model card, Nemotron 3.5 Decision 8B is **not a standalone replacement** for dedicated safety/guardrail models, and its confidence values are **not calibrated probabilities of correctness**. In production, layer deterministic rules/regex alongside decision-model thresholds tuned on your own labeled traffic.
- **Text & JSON Only:** Nemotron 3.5 Decision 8B accepts text and JSON up to **131,072 tokens (128K)**; run OCR before passing scanned documents or images.

---

## References
- [Ollama Model Page (`nemotron-3.5-decision`)](https://ollama.com/library/nemotron-3.5-decision)
- [NVIDIA Technical Blog](https://developer.nvidia.com/blog/nvidia-nemotron-3-5-decision-brings-fast-accurate-decisions-to-ai-agents/)
- [Hugging Face Model Card (`NVIDIA-Nemotron-3.5-Decision-8B-BF16`)](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16)
- [Google Gemini Decisions API Docs](https://aistudio.google.com/docs/decisions-api)
