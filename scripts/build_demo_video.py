from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.demo_video.assemble_video import assemble_video
from scripts.demo_video.capture_scenes import capture_all_scenes
from scripts.demo_video.generate_voiceover import generate_all_voiceovers


def main() -> None:
    parser = argparse.ArgumentParser(description="Build 2-minute polished judge demo video for Reonic Site Visit Copilot.")
    parser.add_argument("--provider", choices=["gradium", "gemini", "custom"], default="gradium")
    parser.add_argument("--voice-id", default=None, help="Optional Gradium voice_id or Gemini voice name")
    parser.add_argument("--force-tts", action="store_true", help="Regenerate cached TTS WAVs")
    parser.add_argument("--no-subtitles", action="store_true", help="Omit burned-in subtitles")
    parser.add_argument("--only-tts", action="store_true", help="Stop after generating TTS + manifest")
    parser.add_argument("--only-assemble", action="store_true", help="Skip TTS & Playwright capture, re-run FFmpeg master")
    args = parser.parse_args()

    if not args.only_assemble:
        asyncio.run(generate_all_voiceovers(provider=args.provider, voice_id=args.voice_id, force=args.force_tts))
        if args.only_tts:
            return
        asyncio.run(capture_all_scenes())

    assemble_video(burn_subtitles=not args.no_subtitles)


if __name__ == "__main__":
    main()
