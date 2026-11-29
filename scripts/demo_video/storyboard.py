from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SceneSpec:
    scene_id: str
    title: str
    tts_text: str
    subtitles: tuple[str, ...]
    pad_after_s: float = 0.45


# ~290 words total (~115-120s at natural Gradium pacing + 0.35s crossfades)
SCENES: tuple[SceneSpec, ...] = (
    SceneSpec(
        scene_id="01_intro",
        title="Cold Open — The Site Visit Problem",
        tts_text=(
            "Solar and heat pump installers lose thirty-five minutes per visit to manual checklists, "
            "and still miss costly surprises like asbestos roofs or outdated meter cabinets."
        ),
        subtitles=(
            "Solar & heat-pump installers lose 35 minutes per visit to manual checklists,",
            "and still miss costly surprises like asbestos roofs or outdated meter cabinets.",
        ),
        pad_after_s=0.55,
    ),
    SceneSpec(
        scene_id="02_intake",
        title="Step 1 — Visit Intake & Vonage 2FA",
        tts_text=(
            "Meet Reonic Site Visit Copilot: models extract evidence, deterministic Python decides. "
            "In Step one, we verify arrival with Vonage two-factor S M S and analyze Mister Kramer's visit."
        ),
        subtitles=(
            "Meet Reonic Site Visit Copilot: models extract evidence, deterministic Python decides.",
            "Step 1: verify arrival via Vonage 2FA SMS and analyze Mr. Krämer's visit.",
        ),
        pad_after_s=0.45,
    ),
    SceneSpec(
        scene_id="03_hazards",
        title="Step 2 — Deterministic Hazards & Clickable Evidence",
        tts_text=(
            "Instead of scrolling through fifty-five fields, Step two opens on Action Needed. "
            "Our deterministic hazard engine flags two high-risk blockers: a corrugated asbestos roof "
            "and outdated screw fuses, complete with clickable photo evidence and live Tavily citations "
            "for T R G S five nineteen and V D E forty-one hundred."
        ),
        subtitles=(
            "Step 2 opens on Action Needed — no scrolling through 55 fields.",
            "Deterministic hazard rules flag a possible asbestos roof and outdated screw fuses,",
            "backed by clickable photo evidence and Tavily citations (TRGS 519 & VDE-AR-N 4100).",
        ),
        pad_after_s=0.45,
    ),
    SceneSpec(
        scene_id="04_conflicts_live",
        title="Step 2 — Side-by-Side Conflicts & Live Capture",
        tts_text=(
            "When the homeowner claimed an under-sink heater and a recently redone cabinet, "
            "Gemini vision saw a three-hundred-liter tank and porcelain screw fuses, raising instant side-by-side conflicts. "
            "One click inspects both sources and keeps the photo in zero milliseconds. "
            "Dropping missing photos and a live Gradium voice note updates the checklist and unlocks export."
        ),
        subtitles=(
            "Homeowner vs. photo: Gemini catches a 300L tank & porcelain screw fuses side by side.",
            "One click inspects both sources and resolves each conflict in 0 ms.",
            "Adding missing photos and a live Gradium STT voice note clears the export gate.",
        ),
        pad_after_s=0.45,
    ),
    SceneSpec(
        scene_id="05_checklist_becker",
        title="Full Native Reonic Checklist + Mr. Becker Cutaway",
        tts_text=(
            "The full Reonic checklist stays completely native with color-coded blocks and sorted photo slots. "
            "On real thirty-minute consultations like Mister Becker's, spoken photo promises trigger a "
            "Check Consultant Camera Roll First alert before ever texting the homeowner."
        ),
        subtitles=(
            "Full Reonic Checklist stays native — authentic color-coded blocks and sorted photo slots.",
            "On 30-min visits like Mr. Becker's, spoken promises (@ 09:11) flag Check Camera Roll First.",
        ),
        pad_after_s=0.45,
    ),
    SceneSpec(
        scene_id="06_analytics_inst_cust",
        title="Step 3 — Installer & Customer Analytics (F13 Espresso)",
        tts_text=(
            "Step three turns one visit into three tailored views powered by F thirteen Espresso vector diagrams. "
            "Installer Analytics quantifies eighty-seven hundred euros in surprise costs caught early. "
            "Customer Summary builds a jargon-free homeowner report, upgrade journey flowchart, and one-click Vonage S M S."
        ),
        subtitles=(
            "Step 3 turns one visit into 3 tailored views with F13 Espresso vector diagrams.",
            "Installer Analytics quantifies €8,700 in installation-day surprises caught early.",
            "Customer Summary delivers a jargon-free report, upgrade flowchart & Vonage SMS.",
        ),
        pad_after_s=0.45,
    ),
    SceneSpec(
        scene_id="07_final_bench_export",
        title="Step 3 — Final Analysis, OOD Benchmarks & Export Gate",
        tts_text=(
            "Final Analysis tracks evidence provenance, streams OpenTelemetry traces to ClickStack, "
            "and proves accuracy on our blueprint benchmark: ninety-eight point three percent on dev, "
            "and one hundred percent on untouched holdout and unseen heritage-monument and district-heating sites. "
            "Finally, the export gate delivers clean Reonic JSON."
        ),
        subtitles=(
            "Final Analysis: F13 provenance donut, ClickStack OTLP traces & blueprint benchmarks.",
            "98.3% Dev · 100.0% Untouched Holdout + Unseen OOD (Denkmalschutz & Fernwärme).",
            "Export Gate cleared — delivering schema-exact Reonic JSON ready for quoting.",
        ),
        pad_after_s=0.45,
    ),
    SceneSpec(
        scene_id="08_outro",
        title="Closing Impact & Partner Stack",
        tts_text=(
            "From thirty-five minutes down to three — zero guesswork, zero installation-day surprises. "
            "Reonic Site Visit Copilot."
        ),
        subtitles=(
            "35 min → 3 min · €8,700+ surprises caught early · 100% Holdout + Unseen OOD.",
            "Reonic Site Visit Copilot — Big Berlin Hack 2026.",
        ),
        pad_after_s=0.85,
    ),
)

CROSSFADE_S = 0.35
