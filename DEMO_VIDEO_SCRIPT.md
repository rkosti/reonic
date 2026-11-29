# 2-Minute Loom Demo Script — Reonic Site Visit Copilot

**Target length:** `2:00` (120 seconds)  
**Pre-flight check (before hitting Record):**
- Server running locally at `http://localhost:8000` (browser zoomed to 100%, clean window).
- All F13 Espresso SVG diagrams are pre-generated in `data/diagrams/` (zero live F13 calls during recording — instant `0 ms` render).
- Keep `data/demo_voice_note.wav` handy on Desktop if you want to show live Gradium STT.

---

## 0:00 – 0:25 | The Problem, Our Solution & Step 1 (Visit Intake)

**Screen:** Landing page (`Step 1 — Visit Intake`) showing the 4 clean scenario cards.  
**Say:**
> "Solar and heat-pump installers lose 30 to 45 minutes per site visit sorting photos, re-listening to recordings, and typing into checklists—and still miss costly surprises like asbestos roofs or outdated meter cabinets.
>
> We built **Reonic Site Visit Copilot**: a 3-step AI workflow that ingests *any* installer-defined Reonic checklist JSON, unsorted site photos, and the meeting transcript—using Gemini vision and deterministic rules so every single field is backed by clickable evidence.
>
> Here in Step 1, we optionally verify consultant arrival with Vonage 2FA, pick **Mr. Krämer's visit**, and click **Analyze Site Visit**."

**Action:** Click **Analyze Site Visit & Continue →** (advances to Step 2).

---

## 0:25 – 1:10 | Step 2 — Exception-First Review & Live Fixes

**Screen:** `Step 2 — Review & Fix` (`Action Needed` tab open by default).  
**Say:**
> "Instead of forcing the installer to scroll through 25 fields, Step 2 opens on **Action Needed**.
>
> First, our deterministic hazard engine immediately flags two high-risk blockers: a **possible asbestos roof** and an **outdated screw-fuse meter cabinet**, complete with **Tavily regulatory citations** (TRGS 519 and VDE-AR-N 4100).
>
> Second, when the homeowner said *'meter cabinet is fine'* in the transcript, our vision model saw porcelain screw fuses—so it raises a **side-by-side conflict**. One click on **Inspect Photo** opens the slide-over evidence drawer, and **Keep Photo** resolves it in zero milliseconds.
>
> Third, for missing photos, we check the transcript first: if the consultant promised to take a photo at `09:11`, we tell them to check their camera roll before bothering the homeowner. We can also drop a missing photo, paste an email, or upload a **Gradium voice note** to update the checklist live. And clicking **Full Reonic Checklist** shows every native Reonic block and sorted photo."

**Actions:**
1. Click **Inspect photo** on the meter cabinet conflict → show drawer → close → click **✓ Keep Photo**.
2. Click **+ Drop Sample Photo (HAK 3x63A)** (or upload `data/demo_voice_note.wav`).
3. Briefly click **Full Reonic Checklist** tab (2 seconds), then click **Next: Analytics & Handoff →**.

---

## 1:10 – 1:50 | Step 3 — 3-Audience Analytics & F13 Espresso Vector Diagrams

**Screen:** `Step 3 — Analytics & Handoff`.  
**Say:**
> "Step 3 turns that single visit into **three tailored analytics views**, powered by editable vector SVGs from the **F13 Espresso API**:
>
> 1. **Installer Analytics:** Shows admin time saved, photo quality pass rate, and an **F13 vector bar chart** of installation-day surprise costs caught early—over €7,500 on this job alone.
> 2. **Customer Summary:** A jargon-free homeowner report with confirmed facts, transparent next steps, an **F13 home energy journey flowchart**, plus one-click **Vonage SMS** and **Print / Save PDF**.
> 3. **Final Analysis:** An **F13 evidence-provenance donut chart**, live **ClickStack OpenTelemetry** tracing, and our strict evaluation scorecard—**98.3% field accuracy on dev** and **100% on untouched holdout and unseen out-of-distribution sites** like heritage slate roofs and Fernwärme rowhouses."

**Actions:** Click through **Installer Analytics** → **Customer Summary** → **Final Analysis & Benchmarks** (all 3 F13 SVGs render instantly at `0 ms`).

---

## 1:50 – 2:00 | Export Gate & Planner Handoff

**Screen:** Bottom wizard bar (`Export JSON for Planner`).  
**Say:**
> "Finally, the **Export JSON for Planner** gate ensures no visit leaves with unresolved conflicts or missing required fields—handing back clean, schema-exact Reonic JSON ready for immediate quoting. Thank you!"

**Action:** Click **Export JSON for Planner** (or show the readiness gate). End recording.
