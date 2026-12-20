#!/usr/bin/env python3
"""
Stage 2: End-to-End Automated Video Pipeline
  1. Synthesizes ElevenLabs voiceovers (or macOS `say` / silent dry-run) -> audio/scene_XX.mp3
  2. Measures exact audio durations via ffprobe
  3. Renders 864x1080 engineering & architecture slide PNGs via Pillow
  4. Generates audio-synced Charmbracelet VHS .tape files & runs live local terminal demos
  5. Composites 1920x1080 (16:9 YouTube) + 1080x1920 (9:16 Shorts/Reels) MP4s via ffmpeg

Usage:
  python3 playbook/stage2_render_video.py --tts elevenlabs
  python3 playbook/stage2_render_video.py --tts say
  python3 playbook/stage2_render_video.py --slides-only
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import textwrap
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
PLAYBOOK_DIR = Path(__file__).resolve().parent
DEFAULT_MANIFEST = PLAYBOOK_DIR / "episode_manifest.json"
DEFAULT_BUILD = PLAYBOOK_DIR / "build"
DEFAULT_EXPORTS = PLAYBOOK_DIR / "exports"

# Palette: Dark engineering slate + NVIDIA green + Gemini gold accents
BG_COLOR = (13, 17, 23)
CARD_BG = (22, 27, 34)
BORDER_COLOR = (48, 54, 61)
TEXT_PRIMARY = (240, 246, 252)
TEXT_MUTED = (139, 148, 158)
ACCENT_GOLD = (245, 196, 67)
ACCENT_GREEN = (118, 185, 0)
ACCENT_BLUE = (88, 166, 255)
CODE_BG = (10, 13, 18)


def _find_font(size: int, mono: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = (
        [
            "/System/Library/Fonts/Menlo.ttc",
            "/Library/Fonts/JetBrainsMono-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]
        if mono
        else [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # pragma: no cover
        return ImageFont.load_default()


def render_architecture_slide(scene: dict[str, Any], out_path: Path, width: int = 864, height: int = 1080) -> Path:
    """Render a crisp dark-mode engineering & architecture panel for the right half of 16:9 (and top of 9:16)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    f_tag = _find_font(18, mono=True)
    f_title = _find_font(28, mono=False)
    f_head = _find_font(18, mono=False)
    f_body = _find_font(17, mono=False)
    f_code = _find_font(15, mono=True)

    pad = 32
    # Outer subtle border
    draw.rectangle([8, 8, width - 8, height - 8], outline=BORDER_COLOR, width=2)

    y = pad
    # Section tag
    draw.text((pad, y), scene["section_tag"], fill=ACCENT_GREEN, font=f_tag)
    y += 30

    # Title wrapped
    for line in textwrap.wrap(scene["title"], width=38):
        draw.text((pad, y), line, fill=TEXT_PRIMARY, font=f_title)
        y += 34
    y += 12
    draw.line([(pad, y), (width - pad, y)], fill=BORDER_COLOR, width=2)
    y += 18

    # Architecture Flow Diagram Boxes
    draw.text((pad, y), "ARCHITECTURE FLOW", fill=ACCENT_GOLD, font=f_tag)
    y += 28
    nodes = scene["diagram"]["nodes"]
    box_w = width - (2 * pad)
    for idx, node in enumerate(nodes):
        box_h = 46
        fill_c = (26, 36, 28) if idx == len(nodes) - 1 else CARD_BG
        border_c = ACCENT_GREEN if idx == len(nodes) - 1 else ACCENT_BLUE
        draw.rounded_rectangle([pad, y, pad + box_w, y + box_h], radius=8, fill=fill_c, outline=border_c, width=2)
        draw.text((pad + 16, y + 13), node[:64], fill=TEXT_PRIMARY, font=f_body)
        y += box_h
        if idx < len(nodes) - 1:
            cx = width // 2
            draw.line([(cx, y), (cx, y + 16)], fill=ACCENT_GOLD, width=2)
            draw.polygon([(cx - 6, y + 12), (cx + 6, y + 12), (cx, y + 19)], fill=ACCENT_GOLD)
            y += 20

    y += 14
    # Callout strip
    callout = scene["diagram"]["callout"]
    draw.rounded_rectangle([pad, y, width - pad, y + 44], radius=6, fill=(38, 32, 16), outline=ACCENT_GOLD, width=1)
    draw.text((pad + 14, y + 13), f"NOTE: {callout[:78]}", fill=ACCENT_GOLD, font=_find_font(15, mono=False))
    y += 62

    # Metrics Table
    draw.text((pad, y), "VERIFIED SPECS & TELEMETRY", fill=ACCENT_GOLD, font=f_tag)
    y += 26
    for k, v in scene["metrics"]:
        draw.rounded_rectangle([pad, y, width - pad, y + 38], radius=6, fill=CARD_BG, outline=BORDER_COLOR, width=1)
        draw.text((pad + 12, y + 9), f"{k}:", fill=TEXT_MUTED, font=_find_font(16, mono=False))
        draw.text((pad + 265, y + 9), str(v)[:44], fill=TEXT_PRIMARY, font=_find_font(16, mono=False))
        y += 44

    y += 12
    # Code Excerpt Box
    draw.text((pad, y), "CODE / API CONTRACT", fill=ACCENT_GOLD, font=f_tag)
    y += 26
    code_lines = scene["code_excerpt"]
    code_h = max(120, min(height - y - pad, len(code_lines) * 24 + 28))
    draw.rounded_rectangle([pad, y, width - pad, y + code_h], radius=8, fill=CODE_BG, outline=BORDER_COLOR, width=2)
    cy = y + 14
    for cline in code_lines:
        if cy + 20 > y + code_h - 8:
            break
        draw.text((pad + 14, cy), cline[:72], fill=(165, 214, 255), font=f_code)
        cy += 23

    img.save(out_path, format="PNG")
    return out_path


def synthesize_elevenlabs(payload: dict[str, Any], out_mp3: Path, api_key: str, voice_override: str | None = None) -> Path:
    """Call ElevenLabs POST /v1/text-to-speech/{voice_id} and save MP3."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    voice_id = voice_override or payload["voice_id"]
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload["body"]).encode("utf-8"),
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90.0) as resp:
            out_mp3.write_bytes(resp.read())
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ElevenLabs API error ({exc.code}) for {payload['scene_id']}: {err_body}") from exc
    return out_mp3


def synthesize_macos_say(text: str, out_mp3: Path) -> Path:
    """Free local macOS `say` fallback for timing tests without spending ElevenLabs credits."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    aiff_path = out_mp3.with_suffix(".aiff")
    subprocess.run(["say", "-o", str(aiff_path), text], check=True)
    subprocess.run(["ffmpeg", "-y", "-i", str(aiff_path), "-codec:a", "libmp3lame", "-qscale:a", "2", str(out_mp3)], check=True)
    aiff_path.unlink(missing_ok=True)
    return out_mp3


def synthesize_silent_mp3(duration_sec: float, out_mp3: Path) -> Path:
    """Generate a silent MP3 placeholder for CI / offline pipeline testing."""
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=stereo",
            "-t",
            f"{duration_sec:.2f}",
            "-q:a",
            "9",
            "-acodec",
            "libmp3lame",
            str(out_mp3),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return out_mp3


def probe_duration(media_path: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def _format_vhs_type(cmd: str) -> str:
    """Format a VHS Type instruction without invalid backslash-escaped quotes."""
    if '"' not in cmd:
        return f'Type "{cmd}"'
    if "`" not in cmd:
        return f"Type `{cmd}`"
    if "'" not in cmd:
        return f"Type '{cmd}'"
    parts = cmd.split("`")
    return "\n".join(
        part for i, seg in enumerate(parts) for part in ([f"Type `{seg}`"] if seg else []) + (['Type "`"'] if i < len(parts) - 1 else [])
    )


def write_vhs_tape(scene: dict[str, Any], out_tape: Path, out_mp4: Path, target_duration_sec: float) -> Path:
    """Write a Charmbracelet VHS .tape file sized to 1056x1080 matching the scene's audio window."""
    out_tape.parent.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    # Estimate typing + execution overhead, ensure trailing sleep fills narration window
    lines = [
        f'Output "{out_mp4}"',
        'Set Shell "zsh"',
        "Set Width 1056",
        "Set Height 1080",
        "Set FontSize 21",
        "Set Padding 24",
        "Set Framerate 30",
        'Set Theme "Catppuccin Mocha"',
        "Set TypingSpeed 35ms",
        "Set WaitTimeout 120s",
        "",
        "Hide",
        'Type "source .venv/bin/activate 2>/dev/null || true"',
        "Enter",
        "Sleep 300ms",
        "Show",
        "",
    ]

    for cmd in scene["terminal_commands"]:
        lines.append(_format_vhs_type(cmd))
        lines.append("Enter")
        lines.append("Sleep 3s")

    # Add generous pad sleep; ffmpeg tpad will also lock exact audio sync cleanly
    trailing_sleep = max(3, int(round(target_duration_sec * 0.55)))
    lines.append(f"Sleep {trailing_sleep}s")
    out_tape.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_tape


def composite_scene(term_mp4: Path, slide_png: Path, audio_mp3: Path, out_scene_mp4: Path, duration_sec: float) -> Path:
    """Stack terminal (1056x1080) + architecture slide (864x1080) = 1920x1080 locked to audio_mp3 duration."""
    out_scene_mp4.parent.mkdir(parents=True, exist_ok=True)
    term_dur = probe_duration(term_mp4)
    pad_sec = max(0.0, duration_sec - term_dur + 0.15)
    filter_complex = (
        f"[0:v]scale=1056:1080,tpad=stop_mode=clone:stop_duration={pad_sec:.2f},fps=30[left];"
        f"[1:v]scale=864:1080,fps=30[right];"
        f"[left][right]hstack=inputs=2[v]"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(term_mp4),
            "-loop",
            "1",
            "-i",
            str(slide_png),
            "-i",
            str(audio_mp3),
            "-filter_complex",
            filter_complex,
            "-map",
            "[v]",
            "-map",
            "2:a",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-t",
            f"{duration_sec:.2f}",
            str(out_scene_mp4),
        ],
        check=True,
    )
    return out_scene_mp4


def build_concat_filter_complex(num_segments: int) -> str:
    """Build FFmpeg filter_complex to concatenate independent (video, audio) inputs cleanly."""
    if num_segments <= 0:
        raise ValueError("num_segments must be >= 1")
    parts: list[str] = []
    concat_inputs: list[str] = []
    for i in range(num_segments):
        v_idx = 2 * i
        a_idx = 2 * i + 1
        parts.append(f"[{v_idx}:v]fps=30,format=yuv420p,setpts=PTS-STARTPTS[v{i}];")
        parts.append(
            f"[{a_idx}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"asetpts=PTS-STARTPTS[a{i}];"
        )
        concat_inputs.append(f"[v{i}][a{i}]")
    parts.append(f"{''.join(concat_inputs)}concat=n={num_segments}:v=1:a=1[v][a]")
    return "".join(parts)


def concat_av_segments(segments: list[tuple[Path, Path]], out_mp4: Path) -> Path:
    """Concatenate (video_mp4, audio_mp3) segments via filter_complex to avoid AAC concat demuxer corruption."""
    if not segments:
        raise ValueError("segments must not be empty")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd: list[str] = ["ffmpeg", "-y"]
    for video_mp4, audio_mp3 in segments:
        cmd.extend(["-i", str(video_mp4), "-i", str(audio_mp3)])
    cmd.extend(
        [
            "-filter_complex",
            build_concat_filter_complex(len(segments)),
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
    )
    subprocess.run(cmd, check=True)
    return out_mp4


def build_shorts_filter_complex(pad_sec: float) -> str:
    """Build FFmpeg filter_complex stacking 1080x900 top slide + 1080x1020 bottom terminal = 1080x1920."""
    return (
        "[1:v]scale=1080:900:force_original_aspect_ratio=decrease,"
        "pad=1080:900:(ow-iw)/2:(oh-ih)/2:color=#0d1117,fps=30[top];"
        f"[0:v]scale=1080:1020:force_original_aspect_ratio=increase,crop=1080:1020,"
        f"tpad=stop_mode=clone:stop_duration={pad_sec:.2f},fps=30[bot];"
        "[top][bot]vstack=inputs=2[v]"
    )


def export_vertical_shorts(scene_specs: list[tuple[Path, Path, Path, float]], out_mp4: Path) -> Path:
    """Create 1080x1920 vertical Reels/Shorts cut: Top Architecture Card + Bottom Live Terminal."""
    shorts_segments: list[tuple[Path, Path]] = []
    tmp_dir = out_mp4.parent / "_shorts_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for idx, (term_mp4, slide_png, audio_mp3, dur) in enumerate(scene_specs):
        part_mp4 = tmp_dir / f"short_{idx:02d}.mp4"
        term_dur = probe_duration(term_mp4)
        pad_sec = max(0.0, dur - term_dur + 0.15)
        filter_complex = build_shorts_filter_complex(pad_sec)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(term_mp4),
                "-loop",
                "1",
                "-i",
                str(slide_png),
                "-i",
                str(audio_mp3),
                "-filter_complex",
                filter_complex,
                "-map",
                "[v]",
                "-map",
                "2:a",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-ar",
                "44100",
                "-ac",
                "2",
                "-t",
                f"{dur:.2f}",
                str(part_mp4),
            ],
            check=True,
        )
        shorts_segments.append((part_mp4, audio_mp3))
    return concat_av_segments(shorts_segments, out_mp4)


def _audio_meta_path(audio_mp3: Path) -> Path:
    return audio_mp3.with_suffix(".mp3.meta.json")


def _expected_audio_meta(tts_mode: str, payload: dict[str, Any], voice_override: str | None) -> dict[str, str]:
    voice_id = (voice_override or payload["voice_id"]) if tts_mode == "elevenlabs" else tts_mode
    model_id = payload.get("model_id", "") if tts_mode == "elevenlabs" else tts_mode
    return {
        "tts": tts_mode,
        "voice_id": str(voice_id),
        "model_id": str(model_id),
        "text": str(payload["body"]["text"]),
    }


def _cached_audio_mismatches(audio_mp3: Path, expected_meta: dict[str, str]) -> bool:
    meta_path = _audio_meta_path(audio_mp3)
    if not meta_path.exists():
        return False
    try:
        saved = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return True
    return saved != expected_meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Stage 2: Render ElevenLabs audio, slides, VHS terminal & final MP4s.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--build-dir", type=Path, default=DEFAULT_BUILD)
    parser.add_argument("--export-dir", type=Path, default=DEFAULT_EXPORTS)
    parser.add_argument("--tts", choices=["elevenlabs", "say", "silent"], default="elevenlabs")
    parser.add_argument("--force-tts", action="store_true", help="Re-generate audio even if cached MP3 exists.")
    parser.add_argument(
        "--refresh-scenes",
        nargs="+",
        default=[],
        help="Re-synthesize TTS, VHS terminal, and composite only for these scene IDs (reusing cached assets for others).",
    )
    parser.add_argument("--slides-only", action="store_true", help="Only render architecture slide PNGs and VHS tapes.")
    parser.add_argument(
        "--export-only",
        action="store_true",
        help="Reuse existing cached audio and VHS terminal MP4s and only run FFmpeg compositing/export.",
    )
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    payloads_path = PLAYBOOK_DIR / "generated" / "voiceover_payloads.json"
    if not payloads_path.exists():
        from stage1_generate_pack import generate_pack  # type: ignore

        generate_pack(manifest, PLAYBOOK_DIR / "generated")
    payloads = {p["scene_id"]: p for p in json.loads(payloads_path.read_text(encoding="utf-8"))}

    refresh_set = {item.strip() for raw in args.refresh_scenes for item in raw.split(",") if item.strip()}
    known_ids = {s["id"] for s in manifest["scenes"]}
    unknown_ids = sorted(refresh_set - known_ids)
    if unknown_ids:
        raise ValueError(f"Unknown scene ID(s) in --refresh-scenes: {unknown_ids}. Valid IDs: {sorted(known_ids)}")

    api_key = os.environ.get("ELEVENLABS_API_KEY", "")
    voice_override = os.environ.get("ELEVENLABS_VOICE_ID")
    if not args.slides_only and not args.export_only and args.tts == "elevenlabs" and not api_key:
        raise RuntimeError("ELEVENLABS_API_KEY is not set. Export it or run with --tts say / --tts silent.")

    slides_dir = args.build_dir / "slides"
    audio_dir = args.build_dir / "audio"
    tapes_dir = args.build_dir / "tapes"
    term_dir = args.build_dir / "term"
    comp_dir = args.build_dir / "composited"

    scene_segments: list[tuple[Path, Path]] = []
    shorts_specs: list[tuple[Path, Path, Path, float]] = []

    for scene in manifest["scenes"]:
        sid = scene["id"]
        reuse_scene = args.export_only or (bool(refresh_set) and sid not in refresh_set)
        slide_png = render_architecture_slide(scene, slides_dir / f"{sid}.png")
        print(f"[{sid}] Rendered architecture slide -> {slide_png}")

        if args.slides_only:
            est_dur = max(6.0, len(scene["voiceover"].split()) / 2.5)
            write_vhs_tape(scene, tapes_dir / f"{sid}.tape", term_dir / f"{sid}.mp4", est_dur)
            continue

        audio_mp3 = audio_dir / f"{sid}.mp3"
        expected_meta = _expected_audio_meta(args.tts, payloads[sid], voice_override)
        needs_tts = (not reuse_scene) and (
            sid in refresh_set
            or args.force_tts
            or not audio_mp3.exists()
            or _cached_audio_mismatches(audio_mp3, expected_meta)
        )
        if needs_tts:
            if args.tts == "elevenlabs":
                synthesize_elevenlabs(payloads[sid], audio_mp3, api_key=api_key, voice_override=voice_override)
            elif args.tts == "say":
                synthesize_macos_say(scene["voiceover"], audio_mp3)
            else:
                est_dur = max(6.0, len(scene["voiceover"].split()) / 2.5)
                synthesize_silent_mp3(est_dur, audio_mp3)
            _audio_meta_path(audio_mp3).write_text(json.dumps(expected_meta, indent=2), encoding="utf-8")
            print(f"[{sid}] Synthesized audio ({args.tts}) -> {audio_mp3}")
        else:
            if not audio_mp3.exists():
                raise RuntimeError(f"Missing cached audio {audio_mp3}; run without --export-only / --refresh-scenes first.")
            print(f"[{sid}] Using cached audio -> {audio_mp3}")

        dur = probe_duration(audio_mp3)
        term_mp4 = term_dir / f"{sid}.mp4"
        if reuse_scene:
            if not term_mp4.exists():
                raise RuntimeError(f"Missing cached terminal recording {term_mp4}; run full render first.")
            print(f"[{sid}] Using cached terminal clip -> {term_mp4}")
        else:
            tape_path = write_vhs_tape(scene, tapes_dir / f"{sid}.tape", term_mp4, dur)
            if not shutil.which("vhs"):
                raise RuntimeError("`vhs` not found. Install via `brew install vhs ffmpeg`.")
            subprocess.run(["vhs", str(tape_path)], cwd=str(ROOT_DIR), check=True)
            print(f"[{sid}] Recorded live terminal via VHS -> {term_mp4}")

        comp_mp4 = comp_dir / f"{sid}.mp4"
        if not (reuse_scene and comp_mp4.exists()):
            composite_scene(term_mp4, slide_png, audio_mp3, comp_mp4, dur)
        scene_segments.append((comp_mp4, audio_mp3))
        if scene.get("include_in_shorts"):
            shorts_specs.append((term_mp4, slide_png, audio_mp3, dur))

    if args.slides_only:
        print("Slides and .tape files generated (--slides-only).")
        return 0

    yt_out = concat_av_segments(scene_segments, args.export_dir / "youtube_16x9.mp4")
    print(f"\nDONE! Exported 16:9 YouTube video: {yt_out}")
    if shorts_specs:
        reels_out = export_vertical_shorts(shorts_specs, args.export_dir / "shorts_reels_9x16.mp4")
        print(f"DONE! Exported 9:16 Shorts/Reels video: {reels_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
