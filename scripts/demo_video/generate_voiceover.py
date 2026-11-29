from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import io
import json
import os
import struct
import wave
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from scripts.demo_video.storyboard import CROSSFADE_S, SCENES

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

OUT_DIR = ROOT / "data" / "demo_video"
AUDIO_DIR = OUT_DIR / "audio"
MANIFEST_PATH = OUT_DIR / "manifest.json"
SRT_PATH = ROOT / "reonic_demo_2min.srt"

# Default lively English Gradium voice ("Harper" / bright energetic narrator, with Emma fallback); overridable via --voice-id
# Gradium json_config: negative padding_bonus speeds up pacing; higher temp adds expressive liveliness
DEFAULT_GRADIUM_VOICE_ID = os.getenv("GRADIUM_TTS_VOICE_ID", "YTpq7expH9539ERJ")
DEFAULT_GRADIUM_STYLE_SIG = "lively_v2_pb-0.75_temp0.92"
DEFAULT_GEMINI_VOICE = os.getenv("GEMINI_TTS_VOICE", "Puck")


def _normalize_wav_bytes(raw_bytes: bytes) -> tuple[bytes, float]:
    """Repair streaming WAV headers (0xFFFFFFFF data length) and return clean WAV bytes + exact duration."""
    if raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WAVE":
        pos = 12
        channels = 1
        sample_rate = 48000
        bits_per_sample = 16
        pcm_data = b""
        while pos + 8 <= len(raw_bytes):
            chunk_id = raw_bytes[pos : pos + 4]
            chunk_size = struct.unpack_from("<I", raw_bytes, pos + 4)[0]
            pos += 8
            if chunk_id == b"fmt ":
                fmt_bytes = raw_bytes[pos : pos + min(chunk_size, 16)]
                if len(fmt_bytes) >= 16:
                    _, channels, sample_rate, _, _, bits_per_sample = struct.unpack("<HHIIHH", fmt_bytes)
                pos += chunk_size + (chunk_size % 2)
            elif chunk_id == b"data":
                if chunk_size in (0xFFFFFFFF, 0) or pos + chunk_size > len(raw_bytes):
                    pcm_data = raw_bytes[pos:]
                    break
                pcm_data = raw_bytes[pos : pos + chunk_size]
                pos += chunk_size + (chunk_size % 2)
            else:
                if chunk_size == 0xFFFFFFFF or pos + chunk_size > len(raw_bytes):
                    break
                pos += chunk_size + (chunk_size % 2)

        if pcm_data:
            sampwidth = max(bits_per_sample // 8, 1)
            frame_bytes = channels * sampwidth
            trimmed_len = (len(pcm_data) // frame_bytes) * frame_bytes
            pcm_data = pcm_data[:trimmed_len]
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(channels)
                wf.setsampwidth(sampwidth)
                wf.setframerate(sample_rate)
                wf.writeframes(pcm_data)
            duration = (trimmed_len / frame_bytes) / float(sample_rate)
            return buf.getvalue(), duration

    with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
        duration = wf.getnframes() / float(wf.getframerate())
    return raw_bytes, duration


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def _extract_gradium_bytes(result: Any) -> bytes:
    for attr in ("raw_data", "audio", "data", "bytes"):
        val = getattr(result, attr, None)
        if isinstance(val, (bytes, bytearray)) and len(val) > 44:
            return bytes(val)
    if isinstance(result, (bytes, bytearray)):
        return bytes(result)
    raise RuntimeError(f"Unexpected Gradium TTS result type={type(result)} attrs={dir(result)}")


async def _synth_gradium(text: str, voice_id: str) -> bytes:
    import gradium

    api_key = os.getenv("GRADIUM_API_KEY") or os.getenv("gradium") or ""
    if not api_key:
        raise RuntimeError("GRADIUM_API_KEY / gradium key not set in .env")

    client = gradium.GradiumClient(api_key=api_key)
    lively_cfg = {
        "padding_bonus": -0.75,
        "temp": 0.92,
        "cfg_coef": 2.0,
        "rewrite_rules": "en",
    }
    setup: dict[str, Any] = {
        "model_name": "default",
        "output_format": "wav",
        "json_config": lively_cfg,
    }
    if voice_id and voice_id != "default":
        setup["voice_id"] = voice_id
    else:
        setup["voice"] = "default"

    try:
        res = await client.tts(setup=setup, text=text)
        return _extract_gradium_bytes(res)
    except Exception as first_err:
        # Retry with minimal lively padding_bonus if a json_config parameter is rejected
        print(f"[TTS/gradium] Retrying with minimal lively json_config after: {first_err}")
        retry_setup = {
            "model_name": "default",
            "output_format": "wav",
            "json_config": {"padding_bonus": -0.75, "rewrite_rules": "en"},
        }
        if voice_id and voice_id != "default":
            retry_setup["voice_id"] = voice_id
        else:
            retry_setup["voice"] = "default"
        try:
            res = await client.tts(setup=retry_setup, text=text)
            return _extract_gradium_bytes(res)
        except Exception:
            fallback_setup = {"model_name": "default", "voice": "default", "output_format": "wav"}
            res = await client.tts(setup=fallback_setup, text=text)
            return _extract_gradium_bytes(res)


def _synth_gemini(text: str, voice: str) -> bytes:
    from google import genai

    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("gemini") or ""
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY / gemini key not set in .env")

    client = genai.Client(api_key=api_key)
    interaction = client.interactions.create(
        model="gemini-3.8-flash-tts",
        input=[
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "speech_metadata",
                                "style": "clear, confident, warm startup founder presenting a product demo",
                            }
                        ],
                    }
                ],
            }
        ],
        response_format={"type": "audio"},
        generation_config={"speech_config": [{"voice": voice}]},
        store=False,
    )
    if not getattr(interaction, "output_audio", None) or not interaction.output_audio.data:
        raise RuntimeError("Gemini TTS returned no audio data")
    return base64.b64decode(interaction.output_audio.data)


def _fmt_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _build_srt(manifest_scenes: list[dict[str, Any]]) -> str:
    entries: list[str] = []
    idx = 1
    for sc in manifest_scenes:
        t0 = sc["timeline_start_s"] + 0.12
        speech_dur = max(1.0, sc["audio_duration_s"] - 0.15)
        lines: list[str] = sc["subtitles"]
        if not lines:
            continue
        weights = [max(len(line.split()), 1) for line in lines]
        total_w = float(sum(weights))
        cursor = t0
        for line, w in zip(lines, weights):
            seg_dur = speech_dur * (w / total_w)
            seg_end = cursor + max(seg_dur - 0.06, 0.4)
            entries.append(f"{idx}\n{_fmt_srt_time(cursor)} --> {_fmt_srt_time(seg_end)}\n{line}\n")
            cursor += seg_dur
            idx += 1
    return "\n".join(entries)


async def generate_all_voiceovers(
    provider: str = "gradium",
    voice_id: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    effective_voice = voice_id or (
        DEFAULT_GRADIUM_VOICE_ID if provider == "gradium" else DEFAULT_GEMINI_VOICE
    )

    manifest_scenes: list[dict[str, Any]] = []
    timeline_cursor = 0.0

    for i, sc in enumerate(SCENES):
        style_tag = DEFAULT_GRADIUM_STYLE_SIG if provider == "gradium" else "lively_gemini"
        sig = hashlib.sha256(f"{provider}|{effective_voice}|{style_tag}|{sc.tts_text}".encode()).hexdigest()[:12]
        out_wav = AUDIO_DIR / f"{sc.scene_id}_{provider}_{sig}.wav"

        if provider == "custom":
            custom_wav = OUT_DIR / "custom_audio" / f"{sc.scene_id}.wav"
            if not custom_wav.exists():
                raise FileNotFoundError(f"Missing custom audio file: {custom_wav}")
            clean_bytes, dur = _normalize_wav_bytes(custom_wav.read_bytes())
            out_wav.write_bytes(clean_bytes)
        elif force or not out_wav.exists() or out_wav.stat().st_size < 1000:
            print(f"[TTS/{provider}] Synthesizing {sc.scene_id} ({len(sc.tts_text.split())} words)...")
            if provider == "gradium":
                raw = await _synth_gradium(sc.tts_text, effective_voice)
            elif provider == "gemini":
                raw = await asyncio.to_thread(_synth_gemini, sc.tts_text, effective_voice)
            else:
                raise ValueError(f"Unsupported TTS provider: {provider}")
            clean_bytes, dur = _normalize_wav_bytes(raw)
            out_wav.write_bytes(clean_bytes)
            print(f"  -> {out_wav.name} ({dur:.2f}s)")
        else:
            dur = _wav_duration(out_wav)
            print(f"[TTS/{provider}] Cached {sc.scene_id} -> {out_wav.name} ({dur:.2f}s)")

        clip_duration_s = round(dur + sc.pad_after_s, 3)
        start_s = timeline_cursor
        if i > 0:
            start_s = max(0.0, timeline_cursor - CROSSFADE_S)

        manifest_scenes.append(
            {
                "scene_id": sc.scene_id,
                "title": sc.title,
                "tts_text": sc.tts_text,
                "subtitles": list(sc.subtitles),
                "audio_path": str(out_wav.relative_to(ROOT)),
                "audio_duration_s": round(dur, 3),
                "pad_after_s": sc.pad_after_s,
                "clip_duration_s": clip_duration_s,
                "timeline_start_s": round(start_s, 3),
                "timeline_end_s": round(start_s + clip_duration_s, 3),
            }
        )
        timeline_cursor = start_s + clip_duration_s

    manifest = {
        "provider": provider,
        "voice": effective_voice,
        "crossfade_s": CROSSFADE_S,
        "total_duration_s": round(timeline_cursor, 3),
        "scenes": manifest_scenes,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    srt_text = _build_srt(manifest_scenes)
    SRT_PATH.write_text(srt_text, encoding="utf-8")
    (OUT_DIR / "subtitles.srt").write_text(srt_text, encoding="utf-8")

    print(
        f"[TTS] Manifest ready: {len(manifest_scenes)} scenes, total target video duration = "
        f"{manifest['total_duration_s']:.1f}s ({int(timeline_cursor // 60)}:{timeline_cursor % 60:04.1f})"
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate per-scene TTS voiceovers and SRT manifest.")
    parser.add_argument("--provider", choices=["gradium", "gemini", "custom"], default="gradium")
    parser.add_argument("--voice-id", default=None)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    asyncio.run(generate_all_voiceovers(provider=args.provider, voice_id=args.voice_id, force=args.force))


if __name__ == "__main__":
    main()
