from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "demo_video"
TMP_DIR = OUT_DIR / "assembled"
MANIFEST_PATH = OUT_DIR / "manifest.json"
CLIPS_MANIFEST_PATH = OUT_DIR / "clips_manifest.json"
FINAL_MP4 = ROOT / "reonic_demo_mobile_portrait.mp4"
CONTACT_SHEET = OUT_DIR / "qa_contact_sheet.jpg"


def _find_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError("ffmpeg not found in PATH and imageio-ffmpeg not installed") from exc


def _run(cmd: list[str], label: str) -> None:
    print(f"[FFmpeg] {label}...")
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed during '{label}':\n{proc.stderr[-1800:]}")


def _extract_segment(
    ffmpeg: str,
    clip_path: Path,
    start_s: float,
    target_dur: float,
    out_mp4: Path,
) -> None:
    vf = (
        "fps=30,"
        "scale=1080:1920:flags=lanczos:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#0f172a,"
        "tpad=stop_mode=clone:stop_duration=2,"
        "setsar=1"
    )
    cmd = [
        ffmpeg,
        "-y",
        "-ss",
        f"{max(0.0, start_s):.3f}",
        "-i",
        str(clip_path),
        "-t",
        f"{target_dur:.3f}",
        "-vf",
        vf,
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "16",
        "-pix_fmt",
        "yuv420p",
        str(out_mp4),
    ]
    _run(cmd, f"segment {out_mp4.name} ({target_dur:.2f}s)")


def _build_ass_subtitles(manifest: dict[str, Any], ass_path: Path) -> None:
    """Generate clean pill-style ASS subtitles positioned above the sticky bottom wizard bar."""
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,36,&H00FFFFFF,&H00FFFFFF,&H260F172A,&H260F172A,-1,0,0,0,100,100,0,0,3,13,0,2,64,64,170,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    def fmt_ass(sec: float) -> str:
        cs_total = max(0, int(round(sec * 100)))
        hrs, rem = divmod(cs_total, 360_000)
        mins, rem = divmod(rem, 6_000)
        secs, cs = divmod(rem, 100)
        return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"

    events: list[str] = []
    for sc in manifest["scenes"]:
        t0 = float(sc["timeline_start_s"]) + 0.12
        speech_dur = max(1.0, float(sc["audio_duration_s"]) - 0.14)
        lines: list[str] = sc["subtitles"]
        if not lines:
            continue
        weights = [max(len(line.split()), 1) for line in lines]
        total_w = float(sum(weights))
        cursor = t0
        for line, w in zip(lines, weights):
            seg_dur = speech_dur * (w / total_w)
            seg_end = cursor + max(seg_dur - 0.05, 0.4)
            safe_line = line.replace("{", "(").replace("}", ")")
            events.append(f"Dialogue: 0,{fmt_ass(cursor)},{fmt_ass(seg_end)},Default,,0,0,0,,{safe_line}")
            cursor += seg_dur

    ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def assemble_video(burn_subtitles: bool = False) -> Path:
    ffmpeg = _find_ffmpeg()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    clips_info = json.loads(CLIPS_MANIFEST_PATH.read_text(encoding="utf-8"))
    xfade_s = float(manifest.get("crossfade_s", 0.35))

    TMP_DIR.mkdir(parents=True, exist_ok=True)

    scene_video_files: list[tuple[Path, float]] = []
    scene_audio_specs: list[tuple[Path, float]] = []

    for sc in manifest["scenes"]:
        sid = sc["scene_id"]
        target_dur = float(sc["clip_duration_s"])
        audio_path = ROOT / sc["audio_path"]
        scene_audio_specs.append((audio_path, float(sc["timeline_start_s"])))

        if sid == "05_checklist_becker":
            c5a = clips_info["05a_full_checklist"]
            c5b = clips_info["05b_becker"]
            d5a = max(1.0, float(c5a["end_s"]) - float(c5a["start_s"]))
            d5b = max(1.0, target_dur - d5a + 0.25)

            seg5a = TMP_DIR / "seg_05a.mp4"
            seg5b = TMP_DIR / "seg_05b.mp4"
            _extract_segment(ffmpeg, ROOT / c5a["clip"], float(c5a["start_s"]), d5a, seg5a)
            _extract_segment(ffmpeg, ROOT / c5b["clip"], float(c5b["start_s"]), d5b, seg5b)

            seg5 = TMP_DIR / "seg_05_checklist_becker.mp4"
            offset = max(0.2, d5a - 0.25)
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(seg5a),
                    "-i",
                    str(seg5b),
                    "-filter_complex",
                    f"[0:v][1:v]xfade=transition=fade:duration=0.25:offset={offset:.3f},format=yuv420p[v]",
                    "-map",
                    "[v]",
                    "-t",
                    f"{target_dur:.3f}",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "fast",
                    "-crf",
                    "16",
                    str(seg5),
                ],
                "combine 05a + 05b cutaway",
            )
            scene_video_files.append((seg5, target_dur))
        else:
            info = clips_info[sid]
            seg_path = TMP_DIR / f"seg_{sid}.mp4"
            _extract_segment(ffmpeg, ROOT / info["clip"], float(info["start_s"]), target_dur, seg_path)
            scene_video_files.append((seg_path, target_dur))

    # Chain all 8 scene videos with smooth xfade transitions
    v_inputs: list[str] = []
    for p, _ in scene_video_files:
        v_inputs.extend(["-i", str(p)])

    filter_parts: list[str] = []
    cur_label = "0:v"
    cur_total = scene_video_files[0][1]
    for idx in range(1, len(scene_video_files)):
        next_dur = scene_video_files[idx][1]
        offset = max(0.0, cur_total - xfade_s)
        out_label = f"v{idx}"
        filter_parts.append(
            f"[{cur_label}][{idx}:v]xfade=transition=fade:duration={xfade_s:.3f}:offset={offset:.3f}[{out_label}]"
        )
        cur_label = out_label
        cur_total = offset + next_dur

    video_track = TMP_DIR / "video_master.mp4"
    _run(
        [
            ffmpeg,
            "-y",
            *v_inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            f"[{cur_label}]",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            str(video_track),
        ],
        f"xfade {len(scene_video_files)} video scenes ({cur_total:.2f}s)",
    )

    # Mix, brighten vocal presence for lively studio energy, and EBU R128 loudness-normalize narration
    a_inputs: list[str] = []
    a_filters: list[str] = []
    a_mix_refs: list[str] = []
    for idx, (ap, start_s) in enumerate(scene_audio_specs):
        a_inputs.extend(["-i", str(ap)])
        delay_ms = max(0, int(round(start_s * 1000)))
        a_filters.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[a{idx}]")
        a_mix_refs.append(f"[a{idx}]")

    a_filters.append(
        f"{''.join(a_mix_refs)}amix=inputs={len(scene_audio_specs)}:duration=longest:normalize=0,"
        "highpass=f=80,"
        "equalizer=f=3200:t=q:w=1.2:g=2.5,"
        "treble=g=2.0:f=8000,"
        "acompressor=threshold=-20dB:ratio=2.4:attack=8:release=120:makeup=2,"
        "loudnorm=I=-15:TP=-1.5:LRA=11[aout]"
    )

    audio_track = TMP_DIR / "audio_master.wav"
    _run(
        [
            ffmpeg,
            "-y",
            *a_inputs,
            "-filter_complex",
            ";".join(a_filters),
            "-map",
            "[aout]",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "48000",
            str(audio_track),
        ],
        "mix & loudnorm Gradium narration",
    )

    # Final encode with optional crisp ASS burned-in subtitles
    final_vf = "format=yuv420p"
    if burn_subtitles:
        ass_path = TMP_DIR / "subtitles.ass"
        _build_ass_subtitles(manifest, ass_path)
        escaped = str(ass_path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        final_vf = f"ass='{escaped}',format=yuv420p"

    _run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(video_track),
            "-i",
            str(audio_track),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-vf",
            final_vf,
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-shortest",
            "-movflags",
            "+faststart",
            str(FINAL_MP4),
        ],
        f"final master -> {FINAL_MP4.name}",
    )

    # Build visual QA contact sheet (portrait thumbnails, 1 frame every 4s in 6x5 grid)
    _run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(FINAL_MP4),
            "-vf",
            "fps=1/4,scale=270:480,tile=6x5",
            "-frames:v",
            "1",
            "-q:v",
            "3",
            str(CONTACT_SHEET),
        ],
        f"generate QA contact sheet -> {CONTACT_SHEET.name}",
    )

    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        res = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate",
                "-of",
                "json",
                str(FINAL_MP4),
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            print("[FFprobe]", res.stdout.strip())

    print(f"[Assemble] Complete! Final video: {FINAL_MP4} ({FINAL_MP4.stat().st_size / (1024 * 1024):.2f} MB)")
    return FINAL_MP4


def main() -> None:
    parser = argparse.ArgumentParser(description="Assemble final 1080p MP4 from voiceover + Playwright clips.")
    parser.add_argument("--subtitles", action="store_true", help="Burn ASS subtitles into the video (off by default)")
    parser.add_argument("--no-subtitles", action="store_true", help="Omit burned-in subtitles (default)")
    args = parser.parse_args()
    assemble_video(burn_subtitles=bool(args.subtitles and not args.no_subtitles))


if __name__ == "__main__":
    main()
