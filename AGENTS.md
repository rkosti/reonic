# AGENTS.md — Reonic Site Visit Copilot

Developer & coding-agent guide for **Reonic Site Visit Copilot** (Big Berlin Hack 2026 — Reonic Track).

---

## 1. What This Project Does

Reonic Site Visit Copilot is a FastAPI + single-page web application for residential solar PV, battery, and heat-pump installers. Given **unsorted site-visit photos**, a **conversation transcript** (plus optional **Gradium STT** voice notes and follow-up homeowner emails), and **any installer-configured Reonic checklist JSON** (`h360Offer` / `checklist.types.ts`), the app:

1. Extracts visual observations, photo quality issues, and hazard cues from each photo in parallel via **Gemini Vision**.
2. Extracts conversational claims (resolving intra-meeting self-corrections) and spoken photo promises from transcripts, voice notes, and emails.
3. Deterministically reconciles all evidence in pure Python (`0 ms` on human edits) — flagging photo-vs-transcript conflicts, missing required items, camera-roll photo reminders, and €1,200–€4,000+ site blockers with live **Tavily** regulatory citations (`TRGS 519`, `VDE-AR-N 4100`, `R290`).
4. Produces 3-audience live SVG analytics (**Installer**, **Customer**, **Final QA & Benchmarks**), supports **Vonage** arrival 2FA & homeowner SMS drafts, emits **ClickStack OpenTelemetry** spans, and exports planner-ready **Reonic JSON** and standalone **HTML/PDF** reports behind a strict **Export Gate**.

---

## 2. Core Architectural Principle: "Models Extract, Python Decides"

Never collapse perception and reconciliation into a single prompt. The pipeline is strictly split into four stages:

```text
Photos ────────────► Stage 1: Parallel Per-Photo Vision (Gemini 4 Hydrogen, SHA-256 cached)
Transcript / Audio ► Stage 2: Speech & Text Claims (Gradium STT + Gemini 4 Hydrogen, cached)
                           │
                           ▼
                     Stage 3: Pure-Python Deterministic Reconciliation (app/rules.py, 0 ms)
                       - Schema-agnostic Checklist -> Block -> Segment -> Item -> Part parsing
                       - ConditionalAction (partFilled) show/hide evaluation
                       - Source-precedence conflict detection (photo vs. conversation)
                       - Spoken photo promise triage ("Check Consultant Camera Roll First")
                       - Auto-ticked Reonic "Photo quality check" checkboxes
                           │
                           ▼
                     Stage 4: Hazards, Enrichment, Gate & Analytics (app/rules.py + integrations)
                       - 10 deterministic hazard rules + open unlisted_blocker (OOD catch-all)
                       - Cached Tavily regulatory citations on high-risk flags (fail-open)
                       - Export Gate (blocks until 0 conflicts & 0 missing required non-Signature items)
                       - Live native SVG analytics + ClickStack OTLP traces + HTML/PDF/JSON export
```

Because Stages 3–4 are deterministic Python, human overrides, conflict resolutions, and hazard edits recompute in `0 ms` with zero LLM calls.

---

## 3. Repository Layout

| Path | Responsibility |
|---|---|
| `app/schemas.py` | Pydantic models mirroring Reonic's `checklist.types.ts` (all 11 item types, `ConditionalAction`) and `VisitState`, `PhotoObservation`, `Stage2Extraction`, `FilledItem`, `Flag`, `ApiTraceEntry`, `ExportGate`. |
| `app/integrations.py` | External API adapters with SHA-256 disk caching (`data/cache/`) and fail-open behavior: Gemini Vision & Claims (`gemini-4-hydrogen`), Nano Banana Pro (`gemini-3-pro-image`), Gradium STT, Tavily search, Vonage SMS, ClickStack OTLP telemetry. |
| `app/rules.py` | Pure-Python business logic: `reconcile_checklist`, `evaluate_hazards` (10 rules + OOD `unlisted_blocker`), `check_export_gate`, `compute_visit_analytics`, `build_f13_diagram_spec` (live data-driven SVG charts), `render_reonic_report_html`. |
| `app/pipeline.py` | Async pipeline orchestration (`run_visit_pipeline`), incremental updates (`add_photo_incremental`, `add_email_or_note`), 0 ms human actions (`resolve_item_conflict`, `override_item_value`), live `api_trace` builder, `build_missing_sms_draft`, `export_reonic_json`. |
| `app/main.py` | FastAPI server (`app`), checklist/visit persistence (`data/visits/`, `data/uploads/`, `data/custom_checklists/`), media serving (`/media/...`), and all `/api/*` endpoints. |
| `app/static/index.html` | Zero-build single-file 3-step wizard UI (`Step 1 Intake`, `Step 2 Review & Fix` with Live AI Partner Trace + Action Needed + Full Checklist + Evidence Drawer, `Step 3 Analytics & Handoff`). |
| `checklist/examples/` | Custom installer checklist templates (`site_visit_demo_8q.en.json` focused 8-question showcase, `pv_express_conditional.en.json` conditional EV Wallbox test). |
| `data_reonic_big_hack/` | Official unmodified Reonic challenge schema (`checklist.example.en.json`, `checklist.types.ts`, `transcript-1..3.json`). |
| `data/dataset/` | Blueprint-first evaluation & demo cases across `showcase/` (`demo_8q_kramer`), `dev/` (5 cases), and untouched `holdout/` (3 cases incl. 2 unseen OOD traps: Denkmalschutz & Fernwärme). |
| `data/results.json` | Frozen benchmark scorecard (`splits.dev` and `splits.holdout`). |
| `scripts/build_dataset.py` | Deterministic blueprint-to-expected-output dataset generator + Nano Banana Pro edge photo generator. |
| `scripts/evaluate.py` | Runs benchmark scoring (`--split dev|holdout|all`) and writes `data/results.json`. |
| `scripts/build_demo_video.py` | Local/remote orchestrator for the automated 2-minute 1080p demo video (`scripts/demo_video/`). |
| `scripts/demo_video/` | Audio-first video pipeline: `storyboard.py`, `generate_voiceover.py` (Gradium/Gemini TTS), `cards.py` (1080p HTML intro/outro cards), `capture_scenes.py` (Playwright director), `assemble_video.py` (FFmpeg mastering), `cloud_shell_worker.sh`. |
| `scripts/run_demo_in_cloud_shell.sh` | Packages the workspace and renders `reonic_demo_2min.mp4` persistently inside Google Cloud Shell (`$HOME/reonic-persistent/output/`). |
| `scripts/download_from_cloud_shell.sh` | Pulls rendered video, SRT, and QA frames from Cloud Shell `$HOME`. |
| `tests/` | Deterministic unit, pipeline, and API tests (`test_rules.py`, `test_pipeline.py`, `test_api.py`). |

---

## 4. Key FastAPI Endpoints (`app/main.py`)

| Endpoint | Purpose |
|---|---|
| `GET /` | Serves `app/static/index.html`. |
| `GET /api/bootstrap` | Returns available checklists, demo cases (`showcase`, `dev`, `holdout`), saved visits, and `data/results.json` benchmark. |
| `POST /api/checklists/upload` | Validates and stores a custom Reonic checklist JSON. |
| `POST /api/visits/load-demo/{split}/{case_id}` | Loads a fresh copy of a dataset case into `data/visits/`. |
| `POST /api/visits/{visit_id}/run` | Runs Stages 1–4 (`run_visit_pipeline`) and records ClickStack OTLP span. |
| `POST /api/visits/{visit_id}/items/{item_id}/resolve` | 0 ms conflict resolution (`{"side": "photo" \| "transcript"}`). |
| `PATCH /api/visits/{visit_id}/items/{item_id}` | 0 ms manual field override. |
| `PATCH /api/visits/{visit_id}/flags/{rule_id}` | 0 ms hazard acknowledge / edit / dismiss. |
| `POST /api/visits/{visit_id}/photos` | Live photo upload → single Gemini Vision call + 0 ms recompute. |
| `POST /api/visits/{visit_id}/photos/sample/{sample_name}` | 1-click demo helper attaching a `data/generated_images/` photo. |
| `POST /api/visits/{visit_id}/voice-note` | Audio upload → Gradium STT → Stage 2 claim extraction + 0 ms recompute. |
| `POST /api/visits/{visit_id}/voice-note/sample` | 1-click demo helper running `data/demo_voice_note.wav` through Gradium STT. |
| `POST /api/visits/{visit_id}/email` | Text/email paste → Stage 2 claim extraction + 0 ms recompute. |
| `POST /api/visits/{visit_id}/2fa/send` & `/verify` | Vonage 6-digit arrival verification flow (supports `dry_run: true`). |
| `GET /api/visits/{visit_id}/sms-draft` & `POST .../ask-homeowner` | Builds and sends Vonage missing-info SMS (skips camera-roll promised photos). |
| `GET /api/visits/{visit_id}/analytics` | Returns `installer`, `customer`, and `final_analysis` payloads. |
| `GET /api/visits/{visit_id}/diagram/{kind}` | Returns live data-driven native SVG (`installer` \| `customer` \| `final_analysis`). |
| `GET /api/visits/{visit_id}/export` & `/export-html` | Gated planner JSON / standalone HTML+PDF report (`409` if gate locked unless `?draft=true`). |

---

## 5. Environment & Partner APIs (`.env`)

`app/integrations.py` loads `.env` from the repo root. Supported keys (all optional/fail-open when cached or mocked in tests):

- `gemini` (or `GEMINI_API_KEY`): `gemini-4-hydrogen` (vision + claims), `gemini-3-pro-image` (dataset image gen), `gemini-3.8-flash-tts` (optional TTS).
- `gradium` (or `GRADIUM_API_KEY`): Gradium STT (live field voice notes) & Gradium TTS (demo video narration).
- `tavily` (or `TAVILY_API_KEY`): Regulatory citation lookup cached in `data/cache/tavily_citations.json`.
- `vonage` (or `VONAGE_API_SECRET`) + `VONAGE_API_KEY`: Arrival 2FA & homeowner SMS.
- `CLICKSTACK_OTLP_ENDPOINT` + `CLICKSTACK_API_KEY`: OpenTelemetry HTTP span export (never falls back to localhost when unset).

---

## 6. Common Commands

```bash
# Install dependencies (Python 3.11+, managed by uv)
uv sync

# Run deterministic test suite (no external API calls required)
.venv/bin/python -m pytest tests/ -v

# Start local development server (http://localhost:8000)
.venv/bin/uvicorn app.main:app --reload --port 8000

# Run evaluation benchmark (uses cached Gemini outputs in data/cache/)
.venv/bin/python scripts/evaluate.py --split all

# Render 2-minute 1080p demo video in Google Cloud Shell (no local ffmpeg/Playwright needed)
bash scripts/run_demo_in_cloud_shell.sh
# Download outputs later if launched with --detach
bash scripts/download_from_cloud_shell.sh
```

---

## 7. Critical Invariants & Gotchas for Agents

1. **Zero hardcoded checklist UUIDs in `app/rules.py` or `app/integrations.py`:** Every prompt and rule must derive item IDs, titles, and options dynamically from `ReonicChecklist` so uploaded custom checklists work out of the box.
2. **Never hallucinate missing fields:** Unobserved fields MUST remain `status="missing"` with `value=None` so the Export Gate and missing-info triage stay honest.
3. **Avoid inline JSON in HTML `onclick='...'` attributes:** Transcript quotes frequently contain apostrophes (`don't`, `doesn't`). In `app/static/index.html`, always pass evidence objects through `registerEvidence(ev)` / `openEvidenceByIndex(idx)`.
4. **Benchmark JSON shape (`data/results.json`):** Metrics live under `benchmark.splits.dev` and `benchmark.splits.holdout` with keys `visit_count`, `field_accuracy`, `image_slot_f1`, `conflict_recall`, `hazard_recall`, and `abstention_rate`.
5. **Holdout split integrity:** Never tune prompts or rules specifically against `data/dataset/holdout/` cases (`Denkmalschutz`, `Fernwärme`); OOD hazards must flow through the open `unlisted_hazard` / `unlisted_blocker` channel.
6. **Persistent demo video builds:** `scripts/run_demo_in_cloud_shell.sh` installs disposable `venv` + Chromium in Cloud Shell `/tmp/` (preserving the 5 GB `$HOME` quota), persists finished MP4/QA frames to `$HOME/reonic-persistent/output/`, and deletes `.env` on script exit.
7. **Git hygiene:** Keep changes on `main` unless explicitly requested otherwise. `data/cache/`, `data/visits/`, `data/demo_video/`, and `reonic_demo_2min.mp4` are gitignored.
