from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SceneSpec:
    scene_id: str
    title: str
    tts_text: str
    subtitles: tuple[str, ...]
    pad_after_s: float = 0.28


# ~205 punchy words (~100-115s with lively Gradium pacing + 0.35s crossfades -> crisp & under 2:00!)
SCENES: tuple[SceneSpec, ...] = (
    SceneSpec(
        scene_id="01_intro",
        title="Cold Open — The Site Visit Problem",
        tts_text=(
            "Solar and heat-pump installers lose thirty-five minutes on every single visit to manual checklists — "
            "and still get blindsided by costly asbestos roofs or outdated meter cabinets!"
        ),
        subtitles=(
            "Solar & heat-pump installers lose 35 minutes per visit to manual checklists,",
            "and still get blindsided by costly asbestos roofs or outdated meter cabinets.",
        ),
        pad_after_s=0.35,
    ),
    SceneSpec(
        scene_id="02_intake",
        title="Step 1 — Focused 8-Question Intake & Vonage 2FA",
        tts_text=(
            "Meet Reonic Site Visit Copilot! Right here in Step one, we verify consultant arrival with Vonage two-factor S M S — "
            "and launch Mister Kramer's focused eight-question visit!"
        ),
        subtitles=(
            "Meet Reonic Site Visit Copilot — every input routes to the right AI partner.",
            "Step 1: verify arrival via Vonage 2FA SMS & analyze Mr. Krämer's 8-question visit.",
        ),
        pad_after_s=0.28,
    ),
    SceneSpec(
        scene_id="03_hazards",
        title="Step 2 — Live Partner Routing, Gemini Vision & Tavily Citations",
        tts_text=(
            "Look at Step two — live A I routing right on screen! Gemini Vision sorts every site photo straight into checklist slots, "
            "while our deterministic hazard engine catches an asbestos roof and outdated screw fuses, pulling live Tavily citations for T R G S five nineteen and V D E forty-one hundred!"
        ),
        subtitles=(
            "Live AI Partner Trace: Photos -> Gemini Vision -> Checklist Fields.",
            "Asbestos & screw-fuse hazards trigger live Tavily regulatory searches",
            "(TRGS 519 & VDE-AR-N 4100), backed by clickable photo evidence.",
        ),
        pad_after_s=0.28,
    ),
    SceneSpec(
        scene_id="04_conflicts_live",
        title="Step 2 — Conflicts + Live Gradium Audio & Gemini Photo",
        tts_text=(
            "When homeowner claims clash with site photos, both conflicts resolve with one click — in zero milliseconds! "
            "Then, one tap sends field audio straight to Gradium speech-to-text, filling roof pitch at thirty-two degrees, "
            "while Gemini Vision sorts the missing service connection box. Boom — all eight questions verified and unlocked!"
        ),
        subtitles=(
            "Gemini Vision vs. Customer Speech: 2 conflicts resolved in 0 ms.",
            "1 click sends field audio to Gradium STT -> fills Roof Pitch = 32 degrees.",
            "Gemini Vision sorts the missing HAK photo -> 8/8 Verified & Unlocked!",
        ),
        pad_after_s=0.28,
    ),
    SceneSpec(
        scene_id="05_checklist_becker",
        title="Clean 8-Question Completed Checklist + Mr. Becker Cutaway",
        tts_text=(
            "The finished eight-question checklist stays super clean — tagging every single answer by Gemini, Gradium, or customer speech! "
            "And on full thirty-minute consultations like Mister Becker's, spoken photo promises trigger a Check Camera Roll First alert before ever bothering the homeowner."
        ),
        subtitles=(
            "Uncluttered 8-question checklist: every field tagged by Gemini, Gradium, or Speech.",
            "On 30-min visits like Mr. Becker's, spoken promises flag Check Camera Roll First.",
        ),
        pad_after_s=0.28,
    ),
    SceneSpec(
        scene_id="06_analytics_inst_cust",
        title="Step 3 — Live Data-Driven Installer & Customer Visuals",
        tts_text=(
            "Step three renders instant, data-driven vector visuals directly from the visit! "
            "Installer Analytics spots eight thousand seven hundred euros in surprise costs caught early, "
            "while Customer Summary delivers a jargon-free roadmap and one-click Vonage S M S!"
        ),
        subtitles=(
            "Step 3 renders instant, data-driven vector visuals directly from live visit state.",
            "Installer Analytics catches €8,700 in installation-day surprises early.",
            "Customer Summary builds a jargon-free roadmap, PDF view & Vonage SMS.",
        ),
        pad_after_s=0.28,
    ),
    SceneSpec(
        scene_id="07_final_bench_export",
        title="Step 3 — Live Provenance Donut, OOD Benchmarks & Unlocked HTML Report",
        tts_text=(
            "Final Analysis maps one hundred percent evidence provenance, streams live OpenTelemetry traces to ClickStack, "
            "and scores ninety-eight point three percent on dev — and a full one hundred percent on untouched holdout and unseen heritage sites! "
            "Now the unlocked export gate generates a clean H T M L and P D F handoff report."
        ),
        subtitles=(
            "Final Analysis: 100% evidence provenance donut + ClickStack OpenTelemetry.",
            "98.3% Dev · 100.0% Untouched Holdout + Unseen OOD (Denkmalschutz & Fernwärme).",
            "8/8 Export Gate Unlocked -> clean, standalone HTML & PDF planner report.",
        ),
        pad_after_s=0.28,
    ),
    SceneSpec(
        scene_id="08_outro",
        title="Closing Impact & Partner Stack",
        tts_text=(
            "From thirty-five minutes down to three — zero guesswork, zero installation-day surprises! "
            "Reonic Site Visit Copilot!"
        ),
        subtitles=(
            "35 min → 3 min · 8/8 Verified · €8,700 Surprises Caught · 100% Holdout + OOD.",
            "Reonic Site Visit Copilot — Big Berlin Hack 2026.",
        ),
        pad_after_s=0.55,
    ),
)

CROSSFADE_S = 0.35
