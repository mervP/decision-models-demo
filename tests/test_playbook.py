import json
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image

PLAYBOOK_DIR = Path(__file__).resolve().parent.parent / "playbook"
sys.path.insert(0, str(PLAYBOOK_DIR))

import stage1_generate_pack as s1  # noqa: E402
import stage2_render_video as s2  # noqa: E402


def test_stage1_manifest_and_pack_generation(tmp_path):
    manifest = s1.load_manifest(PLAYBOOK_DIR / "episode_manifest.json")
    assert manifest["episode_id"] == "ep01-zero-tokens-given"
    assert len(manifest["scenes"]) == 7

    outputs = s1.generate_pack(manifest, tmp_path)
    assert outputs["narration_script"].exists()
    assert outputs["architecture_outline"].exists()
    assert outputs["voiceover_payloads"].exists()

    payloads = json.loads(outputs["voiceover_payloads"].read_text(encoding="utf-8"))
    assert len(payloads) == 7
    assert "previous_text" not in payloads[0]["body"]
    assert "next_text" in payloads[0]["body"]
    assert "previous_text" in payloads[1]["body"]


def test_stage2_renders_architecture_slides_and_tapes(tmp_path):
    manifest = s1.load_manifest(PLAYBOOK_DIR / "episode_manifest.json")
    scene = manifest["scenes"][0]

    slide_path = tmp_path / "scene_01.png"
    s2.render_architecture_slide(scene, slide_path)
    assert slide_path.exists()
    with Image.open(slide_path) as im:
        assert im.size == (864, 1080)

    tape_path = tmp_path / "scene_01.tape"
    mp4_path = tmp_path / "scene_01.mp4"
    s2.write_vhs_tape(scene, tape_path, mp4_path, target_duration_sec=18.0)
    tape_text = tape_path.read_text(encoding="utf-8")
    assert "Set Width 1056" in tape_text
    assert "Set Height 1080" in tape_text
    assert 'Type `ollama run nemotron-3.5-decision "Since 09:12 every checkout returns 500." --ask "Is this ticket urgent?"`' in tape_text
    assert '\\"' not in tape_text


def test_synthesize_elevenlabs_writes_mp3_bytes(tmp_path):
    payload = {
        "scene_id": "scene_01",
        "voice_id": "JBFqnCBsd6RMkjVDRZzb",
        "body": {"text": "Hello engineers.", "model_id": "eleven_v4"},
    }
    out_mp3 = tmp_path / "scene_01.mp3"

    class _FakeResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b"ID3-FAKE-MP3-BYTES"

    with patch("stage2_render_video.urllib.request.urlopen", return_value=_FakeResp()) as mock_open:
        s2.synthesize_elevenlabs(payload, out_mp3, api_key="test-key")

    assert out_mp3.read_bytes() == b"ID3-FAKE-MP3-BYTES"
    req = mock_open.call_args.args[0]
    assert req.headers["Xi-api-key"] == "test-key"
    assert "/v1/text-to-speech/JBFqnCBsd6RMkjVDRZzb" in req.full_url


def test_build_shorts_filter_complex_dimensions():
    fc = s2.build_shorts_filter_complex(1.25)
    assert "scale=1080:900:force_original_aspect_ratio=decrease" in fc
    assert "pad=1080:900:" in fc
    assert "scale=1080:1020:" in fc
    assert "stop_duration=1.25" in fc


def test_build_concat_filter_complex():
    fc = s2.build_concat_filter_complex(2)
    assert "[0:v]fps=30,format=yuv420p,setpts=PTS-STARTPTS[v0];" in fc
    assert "[1:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a0];" in fc
    assert "[2:v]fps=30,format=yuv420p,setpts=PTS-STARTPTS[v1];" in fc
    assert "[3:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a1];" in fc
    assert "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" in fc


def test_concat_av_segments_invokes_ffmpeg_filter(tmp_path):
    segs = [
        (tmp_path / "v0.mp4", tmp_path / "a0.mp3"),
        (tmp_path / "v1.mp4", tmp_path / "a1.mp3"),
    ]
    out_mp4 = tmp_path / "out" / "final.mp4"
    with patch("stage2_render_video.subprocess.run") as mock_run:
        res = s2.concat_av_segments(segs, out_mp4)
    assert res == out_mp4
    cmd = mock_run.call_args.args[0]
    fc_idx = cmd.index("-filter_complex")
    assert "concat=n=2:v=1:a=1[v][a]" in cmd[fc_idx + 1]
    assert "-ar" in cmd and "44100" in cmd
    assert "-ac" in cmd and "2" in cmd
    assert "-f" not in cmd  # no concat demuxer

