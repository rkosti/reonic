from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Literal

from app.integrations import (
    ROOT,
    RULE_TAVILY_QUERIES,
    analyze_photo_gemini,
    extract_claims_gemini,
    lookup_tavily_citation,
    record_visit_telemetry,
)
from app.rules import check_export_gate, evaluate_hazards, reconcile_checklist
from app.schemas import (
    ChecklistItem,
    EvidenceRef,
    FilledItem,
    ImageSlotMatch,
    PhotoObservation,
    ReonicChecklist,
    ReonicTranscript,
    Stage2Extraction,
    TranscriptSegment,
    VisitState,
)

VisionFn = Callable[[str, Path, ReonicChecklist], Awaitable[PhotoObservation]]
ClaimsFn = Callable[[ReonicTranscript, ReonicChecklist], Awaitable[Stage2Extraction]]
TavilyFn = Callable[[str], Awaitable[tuple[str | None, str | None]]]


def _resolve_photo_path(rel_or_abs: str) -> Path:
    p = Path(rel_or_abs)
    return p if p.is_absolute() else (ROOT / p)


def _find_item(checklist: ReonicChecklist, item_id: str) -> ChecklistItem | None:
    for b in checklist.blocks:
        for s in b.segments:
            for it in s.items:
                if it.id == item_id:
                    return it
    return None


def _recompute_deterministic(state: VisitState, checklist: ReonicChecklist) -> VisitState:
    items, visible_ids = reconcile_checklist(
        checklist,
        photo_obs=state.photo_observations,
        stage2=state.stage2,
        photo_map=state.photo_map,
        human_overrides=state.human_overrides,
    )
    flags = evaluate_hazards(
        checklist,
        photo_obs=state.photo_observations,
        stage2=state.stage2,
        items=items,
        visible_ids=visible_ids,
        photo_map=state.photo_map,
    )
    # Preserve any previously fetched Tavily citations on matching rule_ids/texts
    prev_cit = {f.rule_id: (f.citation_title, f.citation_url) for f in state.flags if f.citation_url}
    merged_flags = []
    for f in flags:
        if f.rule_id in prev_cit:
            f.citation_title, f.citation_url = prev_cit[f.rule_id]
        ov = state.flag_overrides.get(f.rule_id)
        if ov:
            if ov.get("dismissed"):
                continue
            upd: dict[str, Any] = {}
            if "level" in ov and ov["level"] is not None:
                upd["level"] = ov["level"]
            if "text" in ov and ov["text"]:
                upd["text"] = ov["text"]
            if "acknowledged" in ov and ov["acknowledged"] is not None:
                upd["acknowledged"] = ov["acknowledged"]
            if upd:
                f = f.model_copy(update=upd)
        merged_flags.append(f)

    gate = check_export_gate(checklist, items, visible_ids)
    return state.model_copy(
        update={
            "items": items,
            "visible_item_ids": visible_ids,
            "flags": merged_flags,
            "export_gate": gate,
        }
    )


async def _enrich_high_flags(state: VisitState, tavily_fn: TavilyFn) -> VisitState:
    updated = []
    for f in state.flags:
        if f.level == "high" and not f.citation_url:
            q = RULE_TAVILY_QUERIES.get(f.rule_id) or f"Germany solar heat pump building rule {f.text[:90]}"
            title, url = await tavily_fn(q)
            if url:
                f = f.model_copy(update={"citation_title": title, "citation_url": url})
        updated.append(f)
    return state.model_copy(update={"flags": updated})


async def run_visit_pipeline(
    state: VisitState,
    checklist: ReonicChecklist,
    *,
    vision_fn: VisionFn = analyze_photo_gemini,
    claims_fn: ClaimsFn = extract_claims_gemini,
    tavily_fn: TavilyFn = lookup_tavily_citation,
) -> VisitState:
    t0 = time.perf_counter()
    sem = asyncio.Semaphore(6)

    async def _one_photo(pid: str, rel: str) -> tuple[str, PhotoObservation]:
        async with sem:
            obs = await vision_fn(pid, _resolve_photo_path(rel), checklist)
            return pid, obs

    missing_pids = [pid for pid in state.photo_map if pid not in state.photo_observations]
    photo_tasks = [_one_photo(pid, state.photo_map[pid]) for pid in missing_pids]

    results, stage2 = await asyncio.gather(
        asyncio.gather(*photo_tasks),
        claims_fn(state.transcript, checklist),
    )

    merged_obs = dict(state.photo_observations)
    for pid, obs in results:
        merged_obs[pid] = obs

    state = state.model_copy(update={"photo_observations": merged_obs, "stage2": stage2})
    state = _recompute_deterministic(state, checklist)
    state = await _enrich_high_flags(state, tavily_fn)
    record_visit_telemetry(state, (time.perf_counter() - t0) * 1000.0)
    return state


def resolve_item_conflict(
    state: VisitState,
    checklist: ReonicChecklist,
    item_id: str,
    side: Literal["photo", "transcript"],
) -> VisitState:
    cur = state.items.get(item_id)
    it = _find_item(checklist, item_id)
    if not cur or not it:
        return state
    chosen_val = cur.photo_candidate if side == "photo" else cur.transcript_candidate
    if chosen_val is None:
        chosen_val = cur.value
    kept_ev = [
        e for e in cur.evidence if (e.type == "photo" if side == "photo" else e.type != "photo")
    ] + [EvidenceRef(type="human", note=f"Resolved conflict in favour of {side}")]
    ov = FilledItem(
        item_id=item_id,
        item_type=it.type,
        title=it.title,
        value=chosen_val,
        status="filled",
        confidence=1.0,
        evidence=kept_ev,
    )
    overrides = dict(state.human_overrides)
    overrides[item_id] = ov
    state = state.model_copy(update={"human_overrides": overrides})
    return _recompute_deterministic(state, checklist)


def override_item_value(
    state: VisitState,
    checklist: ReonicChecklist,
    item_id: str,
    new_value: str | list[str] | None,
) -> VisitState:
    it = _find_item(checklist, item_id)
    if not it:
        return state
    is_empty = new_value is None or new_value == "" or new_value == []
    ov = FilledItem(
        item_id=item_id,
        item_type=it.type,
        title=it.title,
        value=new_value,
        status="missing" if is_empty else "filled",
        confidence=0.0 if is_empty else 1.0,
        evidence=[] if is_empty else [EvidenceRef(type="human", note="Edited manually in Reonic Copilot")],
    )
    overrides = dict(state.human_overrides)
    overrides[item_id] = ov
    state = state.model_copy(update={"human_overrides": overrides})
    return _recompute_deterministic(state, checklist)


async def add_photo_incremental(
    state: VisitState,
    checklist: ReonicChecklist,
    photo_path: Path,
    *,
    target_slot: tuple[str, str] | None = None,
    vision_fn: VisionFn = analyze_photo_gemini,
    tavily_fn: TavilyFn = lookup_tavily_citation,
) -> VisitState:
    next_idx = len(state.photo_map) + 1
    pid = f"photo_{next_idx:02d}"
    while pid in state.photo_map:
        next_idx += 1
        pid = f"photo_{next_idx:02d}"

    try:
        rel_str = str(photo_path.relative_to(ROOT))
    except ValueError:
        rel_str = str(photo_path)

    obs = await vision_fn(pid, photo_path, checklist)
    if target_slot:
        item_id, part_id = target_slot
        if not any(m.item_id == item_id and m.part_id == part_id for m in obs.slot_matches):
            obs.slot_matches.append(ImageSlotMatch(item_id=item_id, part_id=part_id, confidence=1.0))

    new_map = dict(state.photo_map)
    new_map[pid] = rel_str
    new_obs = dict(state.photo_observations)
    new_obs[pid] = obs

    state = state.model_copy(update={"photo_map": new_map, "photo_observations": new_obs})
    state = _recompute_deterministic(state, checklist)
    return await _enrich_high_flags(state, tavily_fn)


async def add_email_or_note(
    state: VisitState,
    checklist: ReonicChecklist,
    text: str,
    source_type: Literal["voice_note", "email"] = "voice_note",
    *,
    claims_fn: ClaimsFn = extract_claims_gemini,
) -> VisitState:
    last_t = state.transcript.segments[-1].timeSeconds if state.transcript.segments else 0.0
    speaker = "Consultant (Voice Note)" if source_type == "voice_note" else "Homeowner (Email)"
    new_seg = TranscriptSegment(
        timeSeconds=round(last_t + 15.0, 1),
        speaker=speaker,
        text=text.strip(),
        source_type=source_type,
    )
    new_tr = ReonicTranscript(
        meetingName=state.transcript.meetingName,
        segments=list(state.transcript.segments) + [new_seg],
    )
    stage2 = await claims_fn(new_tr, checklist)
    state = state.model_copy(update={"transcript": new_tr, "stage2": stage2})
    return _recompute_deterministic(state, checklist)


def build_missing_sms_draft(state: VisitState, checklist: ReonicChecklist) -> str:
    vis_set = set(state.visible_item_ids)
    asks: list[str] = []
    for b in checklist.blocks:
        for s in b.segments:
            for it in s.items:
                if it.id not in vis_set or it.type == "Signature":
                    continue
                fi = state.items.get(it.id)
                if not fi:
                    continue
                if it.type == "Image":
                    for p in fi.image_parts.values():
                        if p.required and p.status != "filled" and not p.promised_in_transcript:
                            asks.append(f"- Photo: {p.title}")
                elif it.required and fi.status == "missing":
                    asks.append(f"- {it.title}")

    if not asks:
        return "Hi! Thank you for the visit today — we have everything needed to prepare your Reonic energy offer."
    bullets = "\n".join(asks[:5])
    return (
        f"Hello from your Reonic installation team! To finalize your offer cleanly, "
        f"could you reply with the following details?\n{bullets}\nThank you!"
    )


def export_reonic_json(state: VisitState) -> dict[str, Any]:
    out_items: dict[str, Any] = {}
    for item_id in state.visible_item_ids:
        fi = state.items.get(item_id)
        if not fi:
            continue
        entry: dict[str, Any] = {
            "title": fi.title,
            "type": fi.item_type,
            "value": fi.value,
            "status": fi.status,
            "confidence": round(fi.confidence, 2),
            "evidence": [e.model_dump(exclude_none=True) for e in fi.evidence],
        }
        if fi.selected_part_ids:
            entry["selected_part_ids"] = fi.selected_part_ids
        if fi.image_parts:
            entry["parts"] = {
                pid: {
                    "title": p.title,
                    "files": p.files,
                    "status": p.status,
                    "note": p.note,
                }
                for pid, p in fi.image_parts.items()
            }
        if fi.note:
            entry["note"] = fi.note
        out_items[item_id] = entry

    return {
        "visit_id": state.visit_id,
        "checklist_id": state.checklist_id,
        "export_ready": state.export_gate.ready,
        "items": out_items,
        "flags": [f.model_dump(exclude_none=True) for f in state.flags],
    }
