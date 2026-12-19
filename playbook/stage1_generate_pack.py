#!/usr/bin/env python3
"""
Stage 1: Research / Manifest -> Standardized Script, Architecture Outline & ElevenLabs Payloads.

Usage:
  python3 playbook/stage1_generate_pack.py
  python3 playbook/stage1_generate_pack.py --manifest playbook/episode_manifest.json --out playbook/generated
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

DEFAULT_MANIFEST = Path(__file__).parent / "episode_manifest.json"
DEFAULT_OUT = Path(__file__).parent / "generated"


def estimate_seconds(text: str, wpm: int = 155) -> float:
    words = len(text.split())
    return max(4.0, round((words / wpm) * 60.0 + 1.2, 1))


def load_manifest(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    required = {"episode_id", "title", "voice_config", "scenes"}
    missing = required - set(data.keys())
    if missing:
        raise ValueError(f"Manifest missing required keys: {sorted(missing)}")
    if not data["scenes"]:
        raise ValueError("Manifest 'scenes' list cannot be empty.")
    return data


def generate_pack(manifest: dict[str, Any], out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = manifest["scenes"]

    # 1. Narration script markdown
    total_sec = 0.0
    script_lines = [
        f"# {manifest['title']} — Narration & Timing Script",
        "",
        f"- **Episode ID:** `{manifest['episode_id']}`",
        f"- **Source Research:** `{manifest.get('source_research', 'N/A')}`",
        f"- **Public Demo Repo:** {manifest.get('repo_url', 'N/A')}",
        "",
        "---",
        "",
    ]
    arch_lines = [
        f"# {manifest['title']} — Architecture & Terminal Storyboard",
        "",
    ]
    tts_payloads: list[dict[str, Any]] = []

    vc = manifest["voice_config"]
    for idx, scene in enumerate(scenes):
        dur = estimate_seconds(scene["voiceover"])
        start_s = int(round(total_sec))
        total_sec += dur
        end_s = int(round(total_sec))
        shorts_badge = " `[SHORTS/REELS]`" if scene.get("include_in_shorts") else ""

        script_lines.extend(
            [
                f"## {scene['section_tag']} — {scene['title']}{shorts_badge}",
                f"- **Scene ID:** `{scene['id']}` | **Est. Window:** `{start_s // 60}:{start_s % 60:02d}–{end_s // 60}:{end_s % 60:02d}` (~{dur:.1f}s, {len(scene['voiceover'].split())} words)",
                f"- **Terminal Commands:** `{' && '.join(scene['terminal_commands'])}`",
                "",
                f"> {scene['voiceover']}",
                "",
            ]
        )

        arch_lines.extend(
            [
                f"## {scene['id']}: {scene['title']}",
                f"- **Flow:** `{' -> '.join(scene['diagram']['nodes'])}`",
                f"- **Callout:** {scene['diagram']['callout']}",
                "- **Key Metrics:**",
                *[f"  - **{k}:** {v}" for k, v in scene["metrics"]],
                "- **Code Excerpt:**",
                "```python",
                *scene["code_excerpt"],
                "```",
                "",
            ]
        )

        prev_text = scenes[idx - 1]["voiceover"] if idx > 0 else None
        next_text = scenes[idx + 1]["voiceover"] if idx + 1 < len(scenes) else None
        payload: dict[str, Any] = {
            "scene_id": scene["id"],
            "voice_id": vc.get("voice_id", "JBFqnCBsd6RMkjVDRZzb"),
            "model_id": vc.get("model_id", "eleven_v4"),
            "body": {
                "text": scene["voiceover"],
                "model_id": vc.get("model_id", "eleven_v4"),
                "voice_settings": {
                    "stability": vc.get("stability", 0.5),
                    "similarity_boost": vc.get("similarity_boost", 0.75),
                },
            },
        }
        if prev_text:
            payload["body"]["previous_text"] = prev_text
        if next_text:
            payload["body"]["next_text"] = next_text
        tts_payloads.append(payload)

    script_lines.insert(5, f"- **Estimated Total Runtime:** `{int(total_sec) // 60}m {int(total_sec) % 60:02d}s`")

    narration_path = out_dir / "narration_script.md"
    arch_path = out_dir / "architecture_outline.md"
    tts_path = out_dir / "voiceover_payloads.json"

    narration_path.write_text("\n".join(script_lines), encoding="utf-8")
    arch_path.write_text("\n".join(arch_lines), encoding="utf-8")
    tts_path.write_text(json.dumps(tts_payloads, indent=2), encoding="utf-8")

    return {
        "narration_script": narration_path,
        "architecture_outline": arch_path,
        "voiceover_payloads": tts_path,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage 1: Generate script, architecture outline & ElevenLabs payloads.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    manifest = load_manifest(args.manifest)
    outputs = generate_pack(manifest, args.out)
    for name, path in outputs.items():
        print(f"Generated {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
