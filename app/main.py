from __future__ import annotations

import json
import random
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from app.integrations import (
    CLICKSTACK_API_KEY,
    CLICKSTACK_OTLP_ENDPOINT,
    DIAGRAMS_DIR,
    ROOT,
    generate_f13_svg,
    init_telemetry,
    send_vonage_sms,
    transcribe_voice_note_gradium,
)
from app.rules import build_f13_diagram_spec, compute_visit_analytics, render_reonic_report_html
from app.pipeline import (
    _recompute_deterministic,
    add_email_or_note,
    add_photo_incremental,
    build_missing_sms_draft,
    export_reonic_json,
    override_item_value,
    resolve_item_conflict,
    run_visit_pipeline,
)
from app.schemas import ApiTraceEntry, ReonicChecklist, VisitState

VISITS_DIR = ROOT / "data" / "visits"
UPLOADS_DIR = ROOT / "data" / "uploads"
CUSTOM_CL_DIR = ROOT / "data" / "custom_checklists"
DATASET_DIR = ROOT / "data" / "dataset"
RESULTS_FILE = ROOT / "data" / "results.json"

for _d in (VISITS_DIR, UPLOADS_DIR, CUSTOM_CL_DIR):
    _d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Reonic Site Visit Copilot", version="0.1.0")
init_telemetry(app)


def _checklist_dirs() -> list[Path]:
    return [
        ROOT / "data_reonic_big_hack",
        ROOT / "checklist" / "examples",
        CUSTOM_CL_DIR,
    ]


def list_checklists() -> dict[str, tuple[Path, ReonicChecklist]]:
    out: dict[str, tuple[Path, ReonicChecklist]] = {}
    for d in _checklist_dirs():
        if not d.exists():
            continue
        for f in sorted(d.glob("*.json")):
            if f.name.startswith("transcript"):
                continue
            try:
                cl = ReonicChecklist.model_validate_json(f.read_text())
                cid = f.stem  # e.g. "checklist.example.en" or "pv_express_conditional.en"
                out[cid] = (f, cl)
            except Exception:
                continue
    return out


def get_checklist_or_404(checklist_id: str) -> ReonicChecklist:
    cls = list_checklists()
    if checklist_id not in cls:
        raise HTTPException(status_code=404, detail=f"Checklist '{checklist_id}' not found")
    return cls[checklist_id][1]


def save_visit(state: VisitState) -> None:
    (VISITS_DIR / f"{state.visit_id}.json").write_text(state.model_dump_json(indent=2))


def load_visit_or_404(visit_id: str) -> VisitState:
    p = VISITS_DIR / f"{visit_id}.json"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"Visit '{visit_id}' not found")
    return VisitState.model_validate_json(p.read_text())


def list_demo_cases() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for split in ("showcase", "dev", "holdout"):
        sp_dir = DATASET_DIR / split
        if not sp_dir.exists():
            continue
        for case_dir in sorted(sp_dir.iterdir()):
            inp = case_dir / "visit_input.json"
            bp = case_dir / "blueprint.json"
            if inp.exists():
                raw = json.loads(inp.read_text())
                desc = ""
                if bp.exists():
                    desc = json.loads(bp.read_text()).get("summary", "")
                cases.append(
                    {
                        "case_id": case_dir.name,
                        "split": split,
                        "title": raw.get("title", case_dir.name),
                        "checklist_id": raw.get("checklist_id", "checklist.example.en"),
                        "photo_count": len(raw.get("photo_map", {})),
                        "description": desc,
                    }
                )
    return cases


class CreateVisitReq(BaseModel):
    title: str = "New Site Visit"
    checklist_id: str = "checklist.example.en"
    homeowner_phone: str = "4915162495729"


class PatchItemReq(BaseModel):
    value: str | list[str] | None = None


class PatchFlagReq(BaseModel):
    level: Literal["high", "medium", "low"] | None = None
    text: str | None = None
    acknowledged: bool | None = None
    dismiss: bool = False


class ResolveConflictReq(BaseModel):
    side: Literal["photo", "transcript"]


class AddTextSourceReq(BaseModel):
    text: str
    source_type: Literal["email", "voice_note"] = "email"


class SwitchChecklistReq(BaseModel):
    checklist_id: str


class OtpSendReq(BaseModel):
    phone: str = "4915162495729"
    dry_run: bool = False


class OtpVerifyReq(BaseModel):
    code: str


class AskHomeownerReq(BaseModel):
    phone: str
    text: str
    dry_run: bool = False


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(ROOT / "app" / "static" / "index.html")


@app.get("/media/{rel_path:path}")
def serve_media(rel_path: str) -> FileResponse:
    target = (ROOT / rel_path).resolve()
    if not str(target).startswith(str(ROOT.resolve())) or not target.is_file():
        raise HTTPException(status_code=404, detail="Media file not found")
    return FileResponse(target)


@app.get("/api/bootstrap")
def api_bootstrap() -> dict[str, Any]:
    cls = list_checklists()
    checklists_info = [
        {
            "id": cid,
            "name": cl.name or f"Reonic {cl.type} Checklist ({cid})",
            "type": cl.type,
            "block_count": len(cl.blocks),
        }
        for cid, (_, cl) in cls.items()
    ]
    saved = []
    for f in sorted(VISITS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
        try:
            st = VisitState.model_validate_json(f.read_text())
            saved.append(
                {
                    "visit_id": st.visit_id,
                    "title": st.title,
                    "checklist_id": st.checklist_id,
                    "ready": st.export_gate.ready,
                }
            )
        except Exception:
            continue

    bench = None
    if RESULTS_FILE.exists():
        try:
            bench = json.loads(RESULTS_FILE.read_text())
        except Exception:
            bench = None

    return {
        "checklists": checklists_info,
        "demo_cases": list_demo_cases(),
        "saved_visits": saved,
        "benchmark": bench,
    }


@app.post("/api/checklists/upload")
async def api_upload_checklist(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    cl = ReonicChecklist.model_validate_json(raw)
    stem = Path(file.filename or "custom_checklist").stem
    out = CUSTOM_CL_DIR / f"{stem}.json"
    out.write_bytes(raw)
    return {"id": stem, "name": cl.name or stem, "checklist": cl.model_dump()}


@app.post("/api/visits")
def api_create_visit(req: CreateVisitReq) -> dict[str, Any]:
    cl = get_checklist_or_404(req.checklist_id)
    vid = f"visit_{uuid.uuid4().hex[:8]}"
    state = VisitState(
        visit_id=vid,
        title=req.title,
        checklist_id=req.checklist_id,
        homeowner_phone=req.homeowner_phone,
    )
    state = _recompute_deterministic(state, cl)
    save_visit(state)
    return {"visit": state.model_dump(), "checklist": cl.model_dump()}


@app.post("/api/visits/load-demo/{split}/{case_id}")
def api_load_demo_case(split: str, case_id: str) -> dict[str, Any]:
    inp = DATASET_DIR / split / case_id / "visit_input.json"
    if not inp.exists():
        raise HTTPException(status_code=404, detail=f"Demo case '{split}/{case_id}' not found")
    state = VisitState.model_validate_json(inp.read_text())
    cl = get_checklist_or_404(state.checklist_id)
    state = _recompute_deterministic(state, cl)
    save_visit(state)
    return {"visit": state.model_dump(), "checklist": cl.model_dump()}


@app.get("/api/visits/{visit_id}")
def api_get_visit(visit_id: str) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    return {"visit": state.model_dump(), "checklist": cl.model_dump()}


@app.post("/api/visits/{visit_id}/switch-checklist")
def api_switch_checklist(visit_id: str, req: SwitchChecklistReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(req.checklist_id)
    # Clear cached observations/claims so next Run AI Copilot extracts against the new checklist IDs
    state = state.model_copy(
        update={
            "checklist_id": req.checklist_id,
            "photo_observations": {},
            "human_overrides": {},
        }
    )
    state = _recompute_deterministic(state, cl)
    save_visit(state)
    return {"visit": state.model_dump(), "checklist": cl.model_dump()}


@app.post("/api/visits/{visit_id}/run")
async def api_run_pipeline(visit_id: str) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    state = await run_visit_pipeline(state, cl)
    save_visit(state)
    return {"visit": state.model_dump(), "checklist": cl.model_dump()}


@app.patch("/api/visits/{visit_id}/items/{item_id}")
def api_patch_item(visit_id: str, item_id: str, req: PatchItemReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    state = override_item_value(state, cl, item_id, req.value)
    save_visit(state)
    return {"visit": state.model_dump()}


@app.post("/api/visits/{visit_id}/items/{item_id}/resolve")
def api_resolve_conflict(visit_id: str, item_id: str, req: ResolveConflictReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    state = resolve_item_conflict(state, cl, item_id, req.side)
    save_visit(state)
    return {"visit": state.model_dump()}


@app.patch("/api/visits/{visit_id}/flags/{rule_id}")
def api_patch_flag(visit_id: str, rule_id: str, req: PatchFlagReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    if not any(f.rule_id == rule_id for f in state.flags):
        raise HTTPException(status_code=404, detail=f"Hazard flag '{rule_id}' not found")
    overrides = dict(state.flag_overrides)
    cur = dict(overrides.get(rule_id, {}))
    if req.dismiss:
        cur["dismissed"] = True
    else:
        cur["dismissed"] = False
        if req.level is not None:
            cur["level"] = req.level
        if req.text is not None and req.text.strip():
            cur["text"] = req.text.strip()
        if req.acknowledged is not None:
            cur["acknowledged"] = req.acknowledged
    overrides[rule_id] = cur
    state = state.model_copy(update={"flag_overrides": overrides})
    state = _recompute_deterministic(state, cl)
    save_visit(state)
    return {"visit": state.model_dump()}


@app.post("/api/visits/{visit_id}/photos")
async def api_upload_photo(
    visit_id: str,
    file: UploadFile = File(...),
    item_id: str | None = Form(default=None),
    part_id: str | None = Form(default=None),
) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    dest_dir = UPLOADS_DIR / visit_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:6]}_{Path(file.filename or 'photo.jpg').name}"
    dest_path = dest_dir / safe_name
    with dest_path.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    target_slot = (item_id, part_id) if (item_id and part_id) else None
    state = await add_photo_incremental(state, cl, dest_path, target_slot=target_slot)
    save_visit(state)
    return {"visit": state.model_dump()}


@app.post("/api/visits/{visit_id}/voice-note")
async def api_add_voice_note(visit_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    audio_bytes = await file.read()
    ext = Path(file.filename or "note.wav").suffix or "wav"
    text = await transcribe_voice_note_gradium(audio_bytes, ext=ext)
    if not text:
        raise HTTPException(status_code=400, detail="Gradium STT returned empty transcription")
    state = await add_email_or_note(state, cl, text=text, source_type="voice_note")
    save_visit(state)
    return {"visit": state.model_dump(), "transcribed_text": text}


@app.post("/api/visits/{visit_id}/voice-note/sample")
async def api_add_sample_voice_note(visit_id: str) -> dict[str, Any]:
    """1-click demo helper: run live Gradium STT on data/demo_voice_note.wav and fill the checklist."""
    wav_path = ROOT / "data" / "demo_voice_note.wav"
    if not wav_path.exists():
        raise HTTPException(status_code=404, detail="Sample voice note data/demo_voice_note.wav not found")
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    text = await transcribe_voice_note_gradium(wav_path.read_bytes(), ext="wav")
    if not text:
        raise HTTPException(status_code=400, detail="Gradium STT returned empty transcription")
    state = await add_email_or_note(state, cl, text=text, source_type="voice_note")
    save_visit(state)
    return {"visit": state.model_dump(), "transcribed_text": text}


@app.post("/api/visits/{visit_id}/email")
async def api_add_email(visit_id: str, req: AddTextSourceReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    state = await add_email_or_note(state, cl, text=req.text, source_type=req.source_type)
    save_visit(state)
    return {"visit": state.model_dump()}


@app.post("/api/visits/{visit_id}/2fa/send")
def api_send_2fa(visit_id: str, req: OtpSendReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    code = f"{random.randint(100000, 999999)}"
    msg = f"Reonic Security: Your energy consultant has arrived. Ask them to confirm code {code}."
    delivery = send_vonage_sms(req.phone, msg, dry_run=req.dry_run)
    state = state.model_copy(update={"otp_code": code, "homeowner_phone": req.phone})
    save_visit(state)
    return {"delivery": delivery, "demo_code": code}


@app.post("/api/visits/{visit_id}/2fa/verify")
def api_verify_2fa(visit_id: str, req: OtpVerifyReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    if not state.otp_code or req.code.strip() != state.otp_code:
        raise HTTPException(status_code=400, detail="Verification code does not match")
    traces = list(state.api_trace) + [
        ApiTraceEntry(
            partner="Vonage SMS",
            action="Verified 6-digit consultant arrival code",
            detail=f"Homeowner phone {state.homeowner_phone} confirmed arrival",
            mapped_to=["Arrival Verified Trust Badge"],
        )
    ]
    state = state.model_copy(update={"arrival_verified": True, "otp_code": None, "api_trace": traces})
    save_visit(state)
    return {"arrival_verified": True, "visit": state.model_dump()}


@app.get("/api/visits/{visit_id}/sms-draft")
def api_sms_draft(visit_id: str) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    return {"draft": build_missing_sms_draft(state, cl), "phone": state.homeowner_phone}


@app.post("/api/visits/{visit_id}/ask-homeowner")
def api_ask_homeowner(visit_id: str, req: AskHomeownerReq) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    delivery = send_vonage_sms(req.phone, req.text, dry_run=req.dry_run)
    state = state.model_copy(update={"homeowner_phone": req.phone})
    save_visit(state)
    return {"delivery": delivery}


@app.get("/api/visits/{visit_id}/export")
def api_export_visit(visit_id: str, draft: bool = False) -> JSONResponse:
    state = load_visit_or_404(visit_id)
    if not draft and not state.export_gate.ready:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Export blocked until conflicts and required items are resolved.",
                "blocking_items": state.export_gate.blocking_items,
            },
        )
    return JSONResponse(export_reonic_json(state))


@app.get("/api/visits/{visit_id}/export-html")
def api_export_visit_html(
    visit_id: str,
    draft: bool = False,
    download: bool = False,
    print_pdf: bool = False,
) -> HTMLResponse:
    state = load_visit_or_404(visit_id)
    if not draft and not state.export_gate.ready:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Export blocked until conflicts and required items are resolved.",
                "blocking_items": state.export_gate.blocking_items,
            },
        )
    cl = get_checklist_or_404(state.checklist_id)
    analytics = compute_visit_analytics(
        cl,
        state,
        benchmark=_load_benchmark(),
        clickstack_configured=bool(CLICKSTACK_OTLP_ENDPOINT and CLICKSTACK_API_KEY),
    )
    diagrams: dict[str, str] = {}
    for kind in ("installer", "customer", "final_analysis"):
        _, live_svg = build_f13_diagram_spec(kind, state, analytics)
        diagrams[kind] = live_svg

    html = render_reonic_report_html(cl, state, analytics, diagrams, auto_print=print_pdf)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{visit_id}_reonic_report.html"'
    return HTMLResponse(content=html, headers=headers)


def _load_benchmark() -> dict[str, Any] | None:
    if RESULTS_FILE.exists():
        try:
            return json.loads(RESULTS_FILE.read_text())
        except Exception:
            return None
    return None


@app.get("/api/visits/{visit_id}/analytics")
def api_visit_analytics(visit_id: str) -> dict[str, Any]:
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    return compute_visit_analytics(
        cl,
        state,
        benchmark=_load_benchmark(),
        clickstack_configured=bool(CLICKSTACK_OTLP_ENDPOINT and CLICKSTACK_API_KEY),
    )


@app.get("/api/visits/{visit_id}/diagram/{kind}")
def api_get_diagram(visit_id: str, kind: Literal["installer", "customer", "final_analysis"]) -> dict[str, Any]:
    """Return crisp, real-time data-driven native SVG chart (0 ms, no external diagram script)."""
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    analytics = compute_visit_analytics(cl, state, benchmark=_load_benchmark())
    spec_name, live_svg = build_f13_diagram_spec(kind, state, analytics)
    return {"kind": kind, "prompt": spec_name, "svg": live_svg, "source": "native_live_svg", "cached": True}


@app.post("/api/visits/{visit_id}/diagram/{kind}")
def api_regenerate_diagram(visit_id: str, kind: Literal["installer", "customer", "final_analysis"]) -> dict[str, Any]:
    """Re-render live data-driven native SVG chart from current visit state."""
    return api_get_diagram(visit_id, kind)


@app.post("/api/visits/{visit_id}/photos/sample/{sample_name}")
async def api_add_sample_photo(
    visit_id: str,
    sample_name: str,
    item_id: str | None = None,
    part_id: str | None = None,
) -> dict[str, Any]:
    """1-click demo helper: drop a generated Nano Banana Pro sample photo into the visit (optionally into a specific slot)."""
    safe = Path(sample_name).name
    src = ROOT / "data" / "generated_images" / safe
    if not src.exists():
        raise HTTPException(status_code=404, detail=f"Sample photo '{safe}' not found")
    state = load_visit_or_404(visit_id)
    cl = get_checklist_or_404(state.checklist_id)
    dest_dir = UPLOADS_DIR / visit_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / f"{uuid.uuid4().hex[:6]}_{safe}"
    shutil.copy2(src, dest_path)
    target_slot = (item_id, part_id) if (item_id and part_id) else None
    state = await add_photo_incremental(state, cl, dest_path, target_slot=target_slot)
    save_visit(state)
    return {"visit": state.model_dump()}
