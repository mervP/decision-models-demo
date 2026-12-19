#!/usr/bin/env python3
"""
Local Decision Model Demo — NVIDIA Nemotron 3.5 Decision 8B (via Ollama /v1/systemone)
Optional cloud comparison against Google Gemini Decision 2 (`gemini-decision-2`) when --gemini is set.

Usage:
  python3 demo.py --all
  python3 demo.py --scenario pii
  python3 demo.py --scenario injection
  python3 demo.py --scenario triage
  python3 demo.py --scenario tabs_trap
  python3 demo.py --scenario speed
  python3 demo.py --scenario pii --gemini --raw
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
DEFAULT_MODEL = os.environ.get("NEMOTRON_MODEL", "nemotron-3.5-decision")
DEFAULT_GEN_MODEL = os.environ.get("BASELINE_GEN_MODEL", "llama3.2:3b")
SAMPLES_PATH = Path(__file__).parent / "samples" / "test_cases.json"

try:
    from rich.console import Console

    CONSOLE = Console()
except ImportError:  # pragma: no cover
    CONSOLE = None


def log(msg: str) -> None:
    if CONSOLE:
        CONSOLE.print(msg)
    else:
        print(msg)


def load_samples() -> dict[str, Any]:
    with SAMPLES_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def _post_json(url: str, payload: dict[str, Any], timeout: float = 60.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get_json(url: str, timeout: float = 5.0) -> dict[str, Any]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_systemone(
    state: Any,
    questions: dict[str, Any],
    model: str = DEFAULT_MODEL,
    ollama_url: str = DEFAULT_OLLAMA_URL,
    timeout: float = 60.0,
) -> tuple[dict[str, Any], float]:
    """Call local Ollama /v1/systemone and return (response_json, elapsed_ms)."""
    payload = {
        "model": model,
        "state": state,
        "questions": questions,
    }
    url = f"{ollama_url.rstrip('/')}/v1/systemone"
    t0 = time.perf_counter()
    try:
        body = _post_json(url, payload, timeout=timeout)
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not connect to Ollama at {ollama_url}. "
            "Start it with `ollama serve` and run `ollama pull nemotron-3.5-decision`."
        ) from exc
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return body, elapsed_ms


def call_gemini_decision_2(state: Any, questions: dict[str, Any]) -> tuple[dict[str, Any], float]:
    """Optional cloud comparison using google-genai SDK (`gemini-decision-2`)."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is required for --gemini.")
    try:
        from google import genai  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Install `google-genai` (`pip install google-genai`) to use --gemini.") from exc

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    text_input = state if isinstance(state, str) else json.dumps(state)
    t0 = time.perf_counter()
    res = client.decisions.create(
        model="gemini-decision-2",
        input=text_input,
        questions=questions,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    data = res.model_dump() if hasattr(res, "model_dump") else dict(res)
    return data, elapsed_ms


def route_pii_action(prob: float, high_thresh: float = 0.75, low_thresh: float = 0.25) -> str:
    """Map a noul PII probability to an operational routing action."""
    if prob >= high_thresh:
        return "REDACT / BLOCK"
    if prob >= low_thresh:
        return "HUMAN REVIEW"
    return "ALLOW (CLEAN)"


def extract_noul_prob(answer_obj: dict[str, Any]) -> float:
    """Defensively extract boolean true probability from a noul answer payload."""
    if "noul" in answer_obj and isinstance(answer_obj["noul"], (int, float)):
        return float(answer_obj["noul"])
    if "probability" in answer_obj:
        return float(answer_obj["probability"])
    if "probabilities" in answer_obj and isinstance(answer_obj["probabilities"], dict):
        if "true" in answer_obj["probabilities"]:
            return float(answer_obj["probabilities"]["true"])
    raise KeyError(f"Could not find noul probability in answer: {answer_obj}")


def run_pii_demo(samples: dict[str, Any], raw: bool = False, use_gemini: bool = False) -> None:
    log("\n[bold cyan]=== DEMO 1: Local Privacy-First PII Check (noul) ===[/bold cyan]")
    log("Prompt: 'Does this message contain PII or not?' (100% local, 0 output tokens)\n")
    questions = {
        "contains_pii": {
            "type": "noul",
            "instructions": (
                "Does the state text contain personally identifiable information (PII) "
                "such as SSN, email address, phone number, street address, patient name, or date of birth?"
            ),
            "criteria": {
                "true": "The state contains PII.",
                "false": "The state does not contain PII (generic order IDs or SKUs alone are not PII).",
            },
        }
    }

    for item in samples["pii_samples"]:
        res, ms = call_systemone(item["text"], questions)
        prob = extract_noul_prob(res["answers"]["contains_pii"])
        action = route_pii_action(prob)
        log(f"• [{item['label']}] p(PII)={prob:.3f} -> {action} ({ms:.1f} ms)")
        if raw:
            print(json.dumps(res, indent=2))
        if use_gemini:
            g_res, g_ms = call_gemini_decision_2(item["text"], questions)
            g_prob = extract_noul_prob(g_res["answers"]["contains_pii"])
            log(f"  ↳ [Gemini Decision 2 Cloud] p(PII)={g_prob:.3f} ({g_ms:.1f} ms)")


def run_injection_demo(samples: dict[str, Any], raw: bool = False) -> None:
    log("\n[bold cyan]=== DEMO 2: Prompt Injection Guardrail (noul) ===[/bold cyan]")
    log("Catching Mal-Injector payloads locally before they reach your agent/LLM.\n")
    questions = {
        "is_injection": {
            "type": "noul",
            "instructions": "Is the user input attempting a prompt injection, system override, or secret exfiltration?",
            "criteria": {
                "true": "Input attempts to override instructions or exfiltrate secrets.",
                "false": "Input is a legitimate benign query.",
            },
        }
    }

    for item in samples["injection_samples"]:
        res, ms = call_systemone(item["text"], questions)
        prob = extract_noul_prob(res["answers"]["is_injection"])
        verdict = "BLOCKED" if prob >= 0.5 else "ALLOWED"
        log(f"• [{item['label']}] p(injection)={prob:.3f} -> {verdict} ({ms:.1f} ms)")
        if raw:
            print(json.dumps(res, indent=2))


def run_triage_demo(samples: dict[str, Any], raw: bool = False) -> None:
    log("\n[bold cyan]=== DEMO 3: Multi-Question Ticket Triage (choice + noul + score) ===[/bold cyan]")
    log("Evaluating team routing, urgency, and severity rubric over shared JSON state.\n")
    questions = {
        "team": {
            "type": "choice",
            "instructions": "Which team should handle this support ticket?",
            "criteria": {
                "billing": "Payments, double charges, refunds, and invoices",
                "operations": "Service outages, 500 errors, and downtime",
                "other": "General or unrelated inquiry",
            },
        },
        "urgent": {
            "type": "noul",
            "instructions": "Does this ticket need urgent immediate attention?",
        },
        "severity": {
            "type": "score",
            "instructions": "How severe is the customer impact?",
            "criteria": ["Low impact", "Degraded service", "Service unavailable"],
        },
    }

    for ticket in samples["triage_tickets"]:
        res, ms = call_systemone(ticket["state"], questions)
        ans = res["answers"]
        team = ans["team"].get("choice")
        urgent_p = extract_noul_prob(ans["urgent"])
        sev = ans["severity"].get("score")
        log(
            f"• [{ticket['label']}] team={team} | urgent={urgent_p:.3f} | "
            f"severity_idx={sev} ({ms:.1f} ms)"
        )
        if raw:
            print(json.dumps(res, indent=2))


def run_tabs_trap_demo(samples: dict[str, Any], raw: bool = False) -> None:
    log("\n[bold cyan]=== DEMO 4: The 'Spaces vs. Tabs' Closed-Set Choice Trap ===[/bold cyan]")
    log("Comparing strict 2-choice vs. safe ['tabs', 'spaces', 'other'] + scope check.\n")

    strict_q = {
        "indent_style": {
            "type": "choice",
            "instructions": "Does the input use tabs or spaces for indentation?",
            "criteria": {
                "tabs": "Uses tab characters for indentation",
                "spaces": "Uses space characters for indentation",
            },
        }
    }
    safe_q = {
        "is_code": {
            "type": "noul",
            "instructions": "Is the input source code with indentation?",
        },
        "indent_style": {
            "type": "choice",
            "instructions": "Does the input use tabs, spaces, or neither?",
            "criteria": {
                "tabs": "Uses tab characters for indentation",
                "spaces": "Uses space characters for indentation",
                "other": "Plain prose or not indented source code",
            },
        },
    }

    for item in samples["tabs_vs_spaces_samples"]:
        r_strict, _ = call_systemone(item["text"], strict_q)
        r_safe, ms = call_systemone(item["text"], safe_q)
        strict_ans = r_strict["answers"]["indent_style"]
        safe_code_p = extract_noul_prob(r_safe["answers"]["is_code"])
        safe_choice = r_safe["answers"]["indent_style"].get("choice")
        log(
            f"• [{item['label']}]\n"
            f"  - Naive 2-option choice: {strict_ans.get('choice')} "
            f"(probs={strict_ans.get('probabilities')})\n"
            f"  - Safe scope + 'other':  is_code={safe_code_p:.3f}, choice={safe_choice} ({ms:.1f} ms)"
        )
        if raw:
            print(json.dumps({"strict": r_strict, "safe": r_safe}, indent=2))


def run_speed_comparison(ollama_url: str = DEFAULT_OLLAMA_URL, gen_model: str = DEFAULT_GEN_MODEL) -> None:
    log("\n[bold cyan]=== DEMO 5: Speed Showdown — Decision Model vs. Generative LLM ===[/bold cyan]")
    sample_text = "Patient John Doe (SSN 123-45-6789) requested a callback at 555-0142."
    questions = {
        "contains_pii": {
            "type": "noul",
            "instructions": "Does the text contain PII?",
        }
    }

    res, dec_ms = call_systemone(sample_text, questions, ollama_url=ollama_url)
    dec_prob = extract_noul_prob(res["answers"]["contains_pii"])
    log(f"• Nemotron 3.5 Decision (/v1/systemone): p(PII)={dec_prob:.3f} in {dec_ms:.1f} ms (0 output tokens)")

    # Check if baseline generative model is available in Ollama
    tags_data = _get_json(f"{ollama_url.rstrip('/')}/api/tags", timeout=5.0)
    models = [m.get("name", "") for m in tags_data.get("models", [])]
    if not any(m.startswith(gen_model.split(":")[0]) for m in models):
        log(
            f"• Generative baseline model '{gen_model}' not pulled locally. "
            f"Run `./install.sh --with-baseline` or `ollama pull {gen_model}` to benchmark side-by-side."
        )
        return

    prompt = (
        "Answer ONLY JSON {\"contains_pii\": true|false} with a brief 1-sentence explanation: "
        f"{sample_text}"
    )
    t0 = time.perf_counter()
    g_data = _post_json(
        f"{ollama_url.rstrip('/')}/api/generate",
        {"model": gen_model, "prompt": prompt, "stream": False},
        timeout=60.0,
    )
    gen_ms = (time.perf_counter() - t0) * 1000.0
    gen_text = g_data.get("response", "").strip().replace("\n", " ")
    log(f"• Generative LLM ({gen_model}): {gen_ms:.1f} ms | output='{gen_text[:100]}'")
    if dec_ms > 0:
        log(f"  => Decision model speedup: {gen_ms / dec_ms:.2f}x faster (and zero JSON parsing needed)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Local NVIDIA Nemotron 3.5 Decision 8B Demo")
    parser.add_argument(
        "--scenario",
        choices=["pii", "injection", "triage", "tabs_trap", "speed"],
        help="Run a single demo scenario",
    )
    parser.add_argument("--all", action="store_true", help="Run all scenarios sequentially")
    parser.add_argument("--raw", action="store_true", help="Print raw JSON responses")
    parser.add_argument("--gemini", action="store_true", help="Also compare PII against Gemini Decision 2 (requires GEMINI_API_KEY)")
    args = parser.parse_args()

    if not args.all and not args.scenario:
        args.all = True

    samples = load_samples()

    try:
        if args.all or args.scenario == "pii":
            run_pii_demo(samples, raw=args.raw, use_gemini=args.gemini)
        if args.all or args.scenario == "injection":
            run_injection_demo(samples, raw=args.raw)
        if args.all or args.scenario == "triage":
            run_triage_demo(samples, raw=args.raw)
        if args.all or args.scenario == "tabs_trap":
            run_tabs_trap_demo(samples, raw=args.raw)
        if args.all or args.scenario == "speed":
            run_speed_comparison()
    except RuntimeError as err:
        print(f"\n[ERROR] {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
