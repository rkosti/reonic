# Reonic Site Visit Copilot

**Big Berlin Hack 2026 — Reonic Track**

An AI copilot for residential solar PV, battery, and heat-pump installers. Given **unsorted site-visit photos**, a **Reonic conversation transcript** (plus optional **Gradium** voice notes and homeowner emails), and **any installer-configured Reonic checklist** (`checklist.types.ts` / `h360Offer`), it fills the checklist with clickable evidence, sorts photos into multi-part slots, flags conflicts and €3,500+ installation blockers, and updates instantaneously when a human edits a field or drops in a missing photo.

---

## Quick Start

Requires Python 3.11+ and [`uv`](https://docs.astral.sh/uv/). Put your API keys in `.env` at the repo root (`gemini`, `gradium`, `tavily`, `vonage`, `CLICKSTACK_OTLP_ENDPOINT`, `CLICKSTACK_API_KEY`).

```bash
# 1. Install dependencies into .venv
uv sync

# 2. Run deterministic unit, pipeline, and API tests
.venv/bin/pytest tests/ -v

# 3. (Optional — already pre-built) Build Nano Banana Pro edge photos & blueprint visits
.venv/bin/python scripts/build_dataset.py

# 4. Run evaluation benchmark (dev & untouched holdout)
.venv/bin/python scripts/evaluate.py --split all

# 5. Start the Reonic Site Visit Copilot workbench
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser.

---

## Pipeline Design: *"Models Extract, Python Decides"*

Rather than stuffing 40 photos, a 30-minute transcript, and a 1,150-line UUID checklist into one brittle prompt, the copilot separates **multimodal perception** from **deterministic reconciliation**:

1. **Stage 1 — Parallel Per-Photo Vision (`app/integrations.py`, `gemini-4-hydrogen`):**
   - Runs one structured vision call per photo via `asyncio.gather` (cached by SHA-256 of image bytes + prompt).
   - Never sees descriptive filenames (uses opaque `photo_01..N` IDs).
   - Outputs matched Reonic `ImagePart` slots (`item_id` + `part_id`), visible choice/text observations with confidence, photo quality (`reflection`, `too_dark`, `blurry`, `obstructed`, `usable`), fixed domain `hazard_cues`, and an open `unlisted_hazard` catch-all for unforeseen blockers.
2. **Stage 2 — Transcript, Voice Note & Email Extraction (`app/integrations.py`, `gemini-4-hydrogen` + `Gradium STT`):**
   - Processes Reonic's `{meetingName, segments: [{timeSeconds, speaker, text}]}` format alongside post-visit **Gradium STT** voice notes and follow-up **homeowner emails**.
   - Resolves **intra-conversation self-corrections** (e.g., customer starts at `"ASAP"` at `00:55`, hears pricing, and settles on `"In 4-6 months"` at `26:50`; homeowner guesses `40°` pitch then reads `35°` off the roofer's invoice).
   - Extracts **Spoken Photo Promises** (`"Let me get a picture of the nameplate on the side"` @ `09:11`) so missing uploads distinguish ***"Check consultant's camera roll first"*** from ***"Ask homeowner via SMS"***.
3. **Stage 3 — Deterministic Checklist Reconciliation (`app/rules.py`):**
   - Natively parses Reonic's official `checklist.types.ts` schema (`Checklist → Block → Segment → Item → Part`), including `ConditionalAction` (`partFilled` show/hide chains) and native block colors — **zero hardcoded UUIDs**, works on any uploaded installer checklist JSON.
   - **Zero hallucination by construction:** no evidence → `status="missing"` and empty value.
   - **Source-precedence conflict resolution:** when photo and conversation disagree on `Radio`/`Checkbox` items, marks `status="conflict"`, pre-fills from domain precedence (photo wins on physical equipment/tiles/scaffolding; conversation wins on customer wishes/timeline/ownership), and attaches both evidence chips for 1-click resolution.
   - **Auto-evaluated Reonic `Photo quality check` item:** deterministically checks/unchecks Reonic's 4 quality checkboxes (`No distracting reflections`, `Correct brightness`, `No fingers/shadows/objects`, `Different angles`) directly from Stage 1 quality flags.
4. **Stage 4 — Deterministic Hazard Flags, Regulatory Citations & Export Gate (`app/rules.py` + `Tavily` + `Vonage`):**
   - Fires 10 domain hazard rules (`TRGS 519` asbestos, `VDE-AR-N 4100` screw-fuse/wooden meter cabinets, `R290` 1 m window/shaft zone, `<5 m` neighbour distance, low cellar ceilings `<2.10 m`, oil tank disposal, blocked scaffolding, unreadable glare/blur photos) plus any `unlisted_hazard`.
   - Enriches `high` flags with cached **Tavily** regulatory links (fail-open, never mutates checklist answers).
   - **Export Gate:** blocks `"Ready for planner"` until all conflicts and required items are resolved (`Signature` items are tracked separately as pending device sign-off). Because Stages 3–4 are pure Python, human edits and conflict clicks update in **`0 ms`**.

---

## Partner Technologies Used

| Partner | Role in Copilot |
|---|---|
| **Google DeepMind (`google-genai`)** | `gemini-4-hydrogen` for parallel per-photo vision & transcript extraction; **Nano Banana Pro (`gemini-3-pro-image`)** to generate 7 photorealistic edge-case & OOD site photos |
| **Gradium** | Post-visit consultant voice notes (`16 kHz` browser WebAudio `.wav` recorder + `.wav` upload → `GradiumClient.stt`) |
| **Tavily** | Cached regulatory reference links attached to `high`-priority planner flags (`TRGS 519`, `VDE-AR-N 4100`, `R290`, `GEG`) |
| **Vonage** | Consultant Arrival 2FA verification SMS + previewed 1-click "Ask Homeowner for Missing Info" SMS |
| **ClickHouse (`ClickStack OTLP`)** | OpenTelemetry HTTP spans (`opentelemetry-instrumentation-fastapi`) recording visit reconciliation counts, export gate readiness, and latency |

---

## Evaluation Benchmark (`dev` vs. Untouched `holdout` + Unseen OOD)

Ground truth is defined **blueprint-first** (`blueprint.json` → deterministic `expected.json`), never derived by an LLM reading the photos. Prompts were tuned strictly on `dev` (`5` visits, including Reonic's full 30-minute `transcript-1.json`), frozen, and run **once** on `holdout` (`3` untouched visits: `1` conditional custom checklist + `2` out-of-distribution traps never mentioned in any prompt: an undisclosed `DENKMALSCHUTZ` heritage monument plaque on a slate roof, and a municipal `Fernwärme` district-heating substation with `<2 m` rowhouse window proximity).

| Split | Visits | Field Accuracy | Photo Slot F1 | Conflict Recall | Hazard Recall | Missing Abstention | Extra Conservative Flags |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`dev`** | 5 | **98.3%** | **93.3%** | **100.0%** | **100.0%** | **100.0%** | 0 |
| **`holdout` (incl. 2 OOD)** | 3 | **100.0%** | **100.0%** | **100.0%** | **100.0%** | **100.0%** | 2 |

---

## Known Limitations

1. **Distant tile geometry without a close-up (`dev_05`):** On street-level wide shots (`20 m+`), interlocking clay `Pantile` vs. `Frankfurt pan tile` profiles look visually similar (`dev_05` predicted `Frankfurt pan tile` instead of `Pantile`), reinforcing why Reonic's checklist includes a dedicated close-up `Photo of a roof tile` slot.
2. **AI-generated vs. real basement imagery:** Both the provided `Images/` set and our Nano Banana Pro additions are AI-generated; real installers encounter harsher motion blur, lens dirt, and tangled wiring where confidence thresholds may trigger more `needs_human` reviews.
3. **Conservative proximity cues on tight urban plots (`holdout_02..03`):** On rowhouses and historic streetscapes where adjoining walls/windows sit `<1 m` from the facade, Stage 1 conservatively raises neighbour-distance or R290 window-proximity flags alongside the primary OOD blocker.
