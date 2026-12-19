# Decision Models Under the Hood: Nemotron 3.5 Decision 8B & Gemini Decision 2 — Narration & Timing Script

- **Episode ID:** `ep01-zero-tokens-given`
- **Source Research:** `gemini_decision_2_and_nemotron_3_5_research.md`
- **Public Demo Repo:** https://github.com/mervP/decision-models-demo
- **Estimated Total Runtime:** `2m 56s`

---

## 01 // SYSTEM ARCHITECTURE — Autoregressive LLMs vs. Single-Pass Decision Models `[SHORTS/REELS]`
- **Scene ID:** `scene_01` | **Est. Window:** `0:00–0:25` (~25.2s, 62 words)
- **Terminal Commands:** `clear && ollama list | grep -E 'NAME|nemotron' && ollama run nemotron-3.5-decision "Since 09:12 every checkout returns 500." --ask "Is this ticket urgent?"`

> Why burn fourteen seconds of autoregressive decoding just to return True or False? Traditional LLMs generate tokens sequentially through a decode loop, forcing brittle JSON parsing downstream. Decision Models flip that architecture: they execute a single prefill forward pass over your state and typed questions, read option logits at a dedicated readout token, and return calibrated probabilities with zero generated output tokens.

## 02 // MODEL INTERNALS — Nemotron 3.5 Decision 8B: Backbone, Weights & License
- **Scene ID:** `scene_02` | **Est. Window:** `0:25–0:50` (~24.4s, 60 words)
- **Terminal Commands:** `clear && sed -n '1,18p' curl_examples.sh`

> Let's look under the hood of NVIDIA Nemotron 3.5 Decision 8B. It is an 8.49-billion-parameter Ministral 3 dense Transformer with fully bidirectional attention. Even though it was post-trained from Nemotron-Labs-Diffusion-8B on over nineteen million decision rows, inference does not run iterative diffusion—it scores logits in one pass. One critical legal detail: the distributed weights ship under OpenMDW-1.1, not Apache 2.0.

## 03 // ATTENTION LAYOUTS — Accuracy Mode vs. Throughput Mode Tradeoff
- **Scene ID:** `scene_03` | **Est. Window:** `0:50–1:21` (~31.0s, 77 words)
- **Terminal Commands:** `clear && python3 demo.py --scenario triage`

> Architecturally, Nemotron 3.5 Decision exposes two attention layouts. Default accuracy mode pairs each question with its own copy of state so state attends directly to the question. Throughput mode encodes state once across multiple questions, cutting compute—and that is what scored 66 on the Artificial Analysis Decision Index at 18 milliseconds locally—but because state cannot attend to questions, accuracy can drop past 2K to 4K tokens. Here it evaluates team, urgency, and severity in a single call.

## 04 // LOCAL PRIVACY GATE — Local PII & Prompt Injection Guardrail (Zero Cloud Egress) `[SHORTS/REELS]`
- **Scene ID:** `scene_04` | **Est. Window:** `1:21–1:48` (~27.1s, 67 words)
- **Terminal Commands:** `clear && python3 demo.py --scenario pii && python3 demo.py --scenario injection`

> Here is the strongest architectural reason to host a decision model locally: PII detection. Sending customer SSNs or medical notes to a cloud API just to ask whether they contain PII defeats privacy. Running Nemotron locally keeps every byte on your machine, returns only a scalar probability, and layers cleanly with deterministic regex. Notice how it ignores clean order IDs while flagging contextual SSNs and prompt-injection overrides.

## 05 // FAILURE MODES — The Closed-Set 'Spaces vs. Tabs' Choice Trap `[SHORTS/REELS]`
- **Scene ID:** `scene_05` | **Est. Window:** `1:48–2:11` (~22.9s, 56 words)
- **Terminal Commands:** `clear && python3 demo.py --scenario tabs_trap`

> Watch out for a subtle production bug with choice questions. Because a decision model normalizes probability mass across the options you supply, passing plain English prose into a strict tabs-versus-spaces classifier forces it to pick one anyway. The architectural fix is mandatory in production: always include an explicit 'other' bucket alongside a parallel noul scope check.

## 06 // LATENCY & CI TESTS — Throughput Benchmark & Automated Pytest Verification `[SHORTS/REELS]`
- **Scene ID:** `scene_06` | **Est. Window:** `2:11–2:31` (~20.2s, 49 words)
- **Terminal Commands:** `clear && python3 demo.py --scenario speed && python3 -m pytest -v -m 'not live'`

> Let's benchmark local Nemotron 3.5 Decision directly against a generative LLM forced to emit JSON, and then run our automated pytest suite. With zero decode steps, there is no token-by-token latency tail and no malformed markdown fences to strip—and unit-testing your routing thresholds keeps policy changes deterministic in CI.

## 07 // ARCHITECTURE VERDICT — When to Pick Gemini Decision 2 vs. Nemotron 3.5 Decision
- **Scene ID:** `scene_07` | **Est. Window:** `2:31–2:57` (~26.0s, 64 words)
- **Terminal Commands:** `clear && python3 demo.py --help`

> So how do you architect the choice? Reach for Gemini Decision 2 when you need native PDFs, audio, video, 256K context, and top-of-leaderboard calibration at 0.138 Brier—just watch the $341-per-million-task cost and aggressive guessing profile. Reach for Nemotron 3.5 Decision 8B when you want local privacy, 18-millisecond latency, custom LoRA fine-tuning, and pennies-on-the-dollar cost. Clone the public repo on screen to test both today.
