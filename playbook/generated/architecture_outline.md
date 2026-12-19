# Decision Models Under the Hood: Nemotron 3.5 Decision 8B & Gemini Decision 2 — Architecture & Terminal Storyboard

## scene_01: Autoregressive LLMs vs. Single-Pass Decision Models
- **Flow:** `Input: state + typed questions -> Bidirectional Prefill Forward Pass -> <SPECIAL_100> Readout Token Logits -> JSON Probabilities (0 Output Tokens)`
- **Callout:** No KV-cache decode loop -> deterministic latency
- **Key Metrics:**
  - **Output Tokens:** 0 tokens (single forward pass)
  - **Question Primitives:** noul | choice | score
  - **Nemotron Endpoint:** POST /v1/systemone
  - **Gemini Endpoint:** POST /v1beta/decisions
- **Code Excerpt:**
```python
POST /v1/systemone
{
  "model": "nemotron-3.5-decision",
  "state": "<text or JSON>",
  "questions": { "urgent": {"type": "noul"} }
}
```

## scene_02: Nemotron 3.5 Decision 8B: Backbone, Weights & License
- **Flow:** `Ministral-3-8B-Instruct (Apache 2.0) -> Nemotron-Labs-Diffusion-8B -> SFT on >19M Decision Rows -> Nemotron 3.5 Decision 8B (OpenMDW-1.1)`
- **Callout:** Bidirectional attention (is_causal: false); NO iterative diffusion
- **Key Metrics:**
  - **Parameters:** 8.49B (34 layers, 4096 hidden)
  - **Context Limit:** 131,072 tokens (128K hard reject)
  - **Footprint:** ~17 GB BF16 | ~7.09 GB NVFP4
  - **License:** OpenMDW-1.1 (NOT Apache 2.0)
- **Code Excerpt:**
```python
# Hugging Face / Transformers >= 5.23.0
decide = pipeline(
  "decision",
  model="nvidia/NVIDIA-Nemotron-3.5-Decision-8B-BF16",
  trust_remote_code=True
)
```

## scene_03: Accuracy Mode vs. Throughput Mode Tradeoff
- **Flow:** `Accuracy: state_sees_own_question (S1<->Q1) -> Throughput: state_sees_no_questions (S once) -> Long Context (>2K-4K): Accuracy Mode Wins -> Short Shared State: Throughput Mode Wins`
- **Callout:** Benchmark both layouts on your own labeled traffic
- **Key Metrics:**
  - **Default Mode:** state_sees_own_question
  - **Packed Mode:** state_sees_no_questions
  - **Max Questions/Req:** 512 (256 options/question)
  - **Local RTX PRO 6000:** ~18 ms median (NVFP4)
- **Code Excerpt:**
```python
# Throughput mode packs N questions over 1 state:
# S encodes once (closed by <SPECIAL_101>)
# Warning: accuracy can drop on >2K-4K contexts
# AA Decision Index v2.1 (NVFP4 throughput): 66
```

## scene_04: Local PII & Prompt Injection Guardrail (Zero Cloud Egress)
- **Flow:** `Untrusted User Message -> Deterministic Regex / Rules -> Local Nemotron 3.5 Decision (noul) -> Route: ALLOW | REVIEW | REDACT`
- **Callout:** 72/72 sensitive-data leaks & 59/66 injections caught (0.48s vs 14.2s)
- **Key Metrics:**
  - **Cloud Egress:** 0 bytes (100% local Ollama)
  - **Thoughtworks Bench:** 0.48s vs 14.2s (Lightning)
  - **AA Non-Hallucination:** 95% (abstain-first profile)
  - **Model Card Caveat:** Layer with dedicated guardrails
- **Code Excerpt:**
```python
def route_pii_action(prob: float) -> str:
    if prob >= 0.75: return "REDACT / BLOCK"
    if prob >= 0.25: return "HUMAN REVIEW"
    return "ALLOW (CLEAN)"
```

## scene_05: The Closed-Set 'Spaces vs. Tabs' Choice Trap
- **Flow:** `Input: Plain English Prose (Out of Scope) -> Naive choice: ['tabs', 'spaces'] -> Forced Pick -> Fix 1: Add explicit 'other' option -> Fix 2: Add parallel noul scope check`
- **Callout:** Closed-set choice ALWAYS sums probability mass to 1.0
- **Key Metrics:**
  - **Root Cause:** Softmax mass forced over listed keys
  - **Fix Pattern:** ['tabs', 'spaces', 'other'] + is_code
  - **Calibration Note:** Confidence != calibrated correctness
  - **D2 Migration Note:** Recalibrate thresholds (0.99 shift)
- **Code Excerpt:**
```python
safe_q = {
  "is_code": {"type": "noul", "instructions": "Is it code?"},
  "indent_style": {"type": "choice",
    "criteria": {"tabs": "...", "spaces": "...", "other": "..."}
  }
}
```

## scene_06: Throughput Benchmark & Automated Pytest Verification
- **Flow:** `Decision Path: /v1/systemone (0 output tok) -> Generative Path: /api/generate (JSON prose) -> Pytest Offline Suite (mocked routing) -> Pytest Live Suite (local Ollama check)`
- **Callout:** Test routing thresholds in CI before deploying
- **Key Metrics:**
  - **Local /v1/systemone:** Single pass, zero JSON parsing
  - **Ollama Download:** ~7.2 GB (runs on Apple Silicon/CUDA)
  - **Offline CI Tests:** pytest -m 'not live' (9 unit tests)
  - **Live Smoke Tests:** pytest -m live
- **Code Excerpt:**
```python
$ pytest -v -m 'not live'
$ pytest -v -m live
# Verified contract: payload shape, thresholds,
# and live PII separation (<0.5 vs >0.5)
```

## scene_07: When to Pick Gemini Decision 2 vs. Nemotron 3.5 Decision
- **Flow:** `Multimodal (PDF/Video/Audio) & 256K -> Gemini Decision 2 -> Local Privacy, LoRA & Text/JSON -> Nemotron 3.5 -> Hybrid Stack: Local Gate -> Cloud Escalation -> Clone: github.com/mervP/decision-models-demo`
- **Callout:** Use Decision Models as your agentic control plane
- **Key Metrics:**
  - **Gemini Decision 2:** AA 79 | 123ms | 256K Multimodal | $0.10/1M
  - **Gemini Caveat:** $341/1M tasks | No caching | 20.5% non-halluc.
  - **Nemotron 3.5 8B:** AA 66 | 18ms local | LoRA in 3.5m | OpenMDW-1.1
  - **Public Demo Repo:** mervP/decision-models-demo
- **Code Excerpt:**
```python
git clone https://github.com/mervP/decision-models-demo.git
cd decision-models-demo && ./install.sh
python3 demo.py --all
# Optional cloud diff: python3 demo.py --scenario pii --gemini
```
