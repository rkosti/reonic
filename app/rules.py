from __future__ import annotations

from typing import Any

from app.schemas import (
    Claim,
    ConditionalAction,
    DISPLAY_ONLY_TYPES,
    EvidenceRef,
    ExportGate,
    FilledImagePart,
    FilledItem,
    Flag,
    ItemVisualObservation,
    PhotoObservation,
    ReonicChecklist,
    ChecklistItem,
    SpokenPhotoPromise,
    Stage2Extraction,
)

CUSTOMER_WISH_KEYWORDS = (
    "wish",
    "desired",
    "smart energy",
    "when should",
    "carried out",
    "competing offer",
    "ownership",
    "date of birth",
    "reduced grid fees",
    "14a",
    "apply for a meter",
    "add-on",
    "requested",
)


def fmt_time(sec: float) -> str:
    m, s = divmod(int(round(sec)), 60)
    return f"{m:02d}:{s:02d}"


def infer_source_pref(item: ChecklistItem) -> str:
    text = f"{item.title} {item.description}".lower()
    if any(k in text for k in CUSTOMER_WISH_KEYWORDS):
        return "transcript"
    return "photo"


def is_condition_met(
    cond: ConditionalAction | None,
    items: dict[str, FilledItem],
    visible_ids: set[str],
) -> bool:
    if cond is None:
        return True
    ref_id = cond.condition.itemId
    part_id = cond.condition.partId
    if ref_id not in visible_ids or ref_id not in items:
        actual_filled = False
    else:
        st = items[ref_id]
        if st.item_type in ("Radio", "Checkbox"):
            actual_filled = part_id in st.selected_part_ids
        elif st.item_type == "Image":
            p = st.image_parts.get(part_id)
            actual_filled = bool(p and p.photo_ids)
        else:
            actual_filled = False
    holds = actual_filled == cond.condition.filled
    return holds if cond.action == "show" else not holds


def _match_part_id(parts: list[dict], part_id: str | None, value: str) -> tuple[str | None, str | None]:
    if part_id:
        for p in parts:
            if p["id"] == part_id:
                return p["id"], p["text"]
    val_norm = value.strip().lower()
    for p in parts:
        if p["text"].strip().lower() == val_norm:
            return p["id"], p["text"]
    for p in parts:
        pt = p["text"].strip().lower()
        if val_norm and (val_norm in pt or pt in val_norm):
            return p["id"], p["text"]
    return None, None


def _is_photo_quality_item(item: ChecklistItem) -> bool:
    return item.type == "Checkbox" and "photo quality" in item.title.lower()


def _fill_photo_quality_item(
    item: ChecklistItem,
    photo_obs: dict[str, PhotoObservation],
    photo_map: dict[str, str],
) -> FilledItem:
    if not photo_obs:
        return FilledItem(
            item_id=item.id,
            item_type="Checkbox",
            title=item.title,
            value=[],
            selected_part_ids=[],
            status="missing",
            note="Upload site photos to evaluate photo quality.",
        )

    obs_list = list(photo_obs.values())
    has_reflection = any(p.quality.reflection for p in obs_list)
    has_dark = any(p.quality.too_dark for p in obs_list)
    has_obstructed = any(p.quality.obstructed or p.quality.blurry for p in obs_list)
    cat_counts: dict[str, int] = {}
    for p in obs_list:
        cat_counts[p.category] = cat_counts.get(p.category, 0) + 1
    multi_angle = len(obs_list) >= 4 or any(c >= 2 for c in cat_counts.values())

    selected_ids: list[str] = []
    selected_texts: list[str] = []
    issues: list[str] = []

    for part in item.checkbox_parts():
        t = part.text.lower()
        ok = False
        if "reflection" in t:
            ok = not has_reflection
            if not ok:
                issues.append("glare/reflections detected")
        elif "brightness" in t:
            ok = not has_dark
            if not ok:
                issues.append("dark/underexposed photo detected")
        elif "finger" in t or "shadow" in t or "object" in t:
            ok = not has_obstructed
            if not ok:
                issues.append("blur/finger/obstruction detected")
        elif "angle" in t:
            ok = multi_angle
        if ok:
            selected_ids.append(part.id)
            selected_texts.append(part.text)

    bad_ev = [
        EvidenceRef(
            type="photo",
            photo_id=p.photo_id,
            file=photo_map.get(p.photo_id),
            note="Quality issue flagged on this photo",
        )
        for p in obs_list
        if not p.quality.usable or p.quality.reflection or p.quality.too_dark or p.quality.obstructed or p.quality.blurry
    ]
    all_ev = bad_ev or [
        EvidenceRef(type="photo", photo_id=obs_list[0].photo_id, file=photo_map.get(obs_list[0].photo_id))
    ]
    return FilledItem(
        item_id=item.id,
        item_type="Checkbox",
        title=item.title,
        value=selected_texts,
        selected_part_ids=selected_ids,
        status="needs_human" if bad_ev else "filled",
        confidence=0.95,
        evidence=all_ev,
        note="; ".join(issues) if issues else "All uploaded photos passed automated quality checks.",
    )


def _reconcile_image_item(
    item: ChecklistItem,
    photo_obs: dict[str, PhotoObservation],
    promises: list[SpokenPhotoPromise],
    photo_map: dict[str, str],
) -> FilledItem:
    parts_out: dict[str, FilledImagePart] = {}
    all_files: list[str] = []
    all_ev: list[EvidenceRef] = []
    any_needs_human = False
    any_req_missing = False

    img_parts = item.image_parts()
    for part in img_parts:
        matched_photos: list[PhotoObservation] = []
        for p in photo_obs.values():
            for sm in p.slot_matches:
                if sm.item_id == item.id and (sm.part_id == part.id or len(img_parts) == 1):
                    matched_photos.append(p)
                    break
        matched_photos = matched_photos[: part.maxAttachments]
        if matched_photos:
            p_ids = [p.photo_id for p in matched_photos]
            p_files = [photo_map.get(pid, pid) for pid in p_ids]
            all_usable = any(p.quality.usable for p in matched_photos)
            ev = [
                EvidenceRef(
                    type="photo",
                    photo_id=p.photo_id,
                    file=photo_map.get(p.photo_id, p.photo_id),
                    note=p.summary or ("Unusable quality — retake" if not p.quality.usable else None),
                )
                for p in matched_photos
            ]
            st = "filled" if all_usable else "needs_human"
            if st == "needs_human":
                any_needs_human = True
            parts_out[part.id] = FilledImagePart(
                part_id=part.id,
                title=part.title,
                required=part.required,
                photo_ids=p_ids,
                files=p_files,
                status=st,
                note=None if all_usable else "Photo shows glare, darkness, blur, or obstruction — retake needed.",
                evidence=ev,
            )
            all_files.extend(p_files)
            all_ev.extend(ev)
        else:
            if part.required:
                any_req_missing = True
            promise = next(
                (
                    pr
                    for pr in promises
                    if pr.item_id == item.id and (pr.part_id == part.id or len(img_parts) == 1)
                ),
                None,
            )
            if promise:
                note = (
                    f"Mentioned in transcript @ {fmt_time(promise.time_seconds)} "
                    f"(\"{promise.quote}\") — check consultant's camera roll / drone SD card first."
                )
                ev = [
                    EvidenceRef(
                        type="transcript",
                        segment_index=promise.segment_index,
                        time_seconds=promise.time_seconds,
                        quote=promise.quote,
                        note="Photo mentioned during visit but missing from uploads",
                    )
                ]
            else:
                note = f"Missing photo for '{part.title}'. Ask consultant or request from homeowner."
                ev = []
            parts_out[part.id] = FilledImagePart(
                part_id=part.id,
                title=part.title,
                required=part.required,
                status="missing",
                promised_in_transcript=bool(promise),
                note=note,
                evidence=ev,
            )
            all_ev.extend(ev)

    if any_needs_human:
        top_status = "needs_human"
    elif any_req_missing or not all_files:
        top_status = "missing"
    else:
        top_status = "filled"

    missing_notes = [p.note for p in parts_out.values() if p.status != "filled" and p.note]
    return FilledItem(
        item_id=item.id,
        item_type="Image",
        title=item.title,
        value=all_files,
        image_parts=parts_out,
        status=top_status,
        confidence=0.9 if all_files else 0.0,
        evidence=all_ev,
        note=" | ".join(missing_notes) if missing_notes else None,
    )


def _reconcile_choice_or_text_item(
    item: ChecklistItem,
    photo_obs: dict[str, PhotoObservation],
    claims: list[Claim],
    photo_map: dict[str, str],
) -> FilledItem:
    vis_hits: list[tuple[PhotoObservation, ItemVisualObservation]] = []
    for p in photo_obs.values():
        for ob in p.observations:
            if ob.item_id == item.id and ob.value.strip():
                vis_hits.append((p, ob))

    claim_hits = [c for c in claims if c.item_id == item.id and c.value.strip()]
    pref = infer_source_pref(item)

    if not vis_hits and not claim_hits:
        return FilledItem(
            item_id=item.id,
            item_type=item.type,
            title=item.title,
            value=[] if item.type == "Checkbox" else None,
            status="missing",
            note=f"No evidence found for '{item.title}'.",
        )

    if item.type == "Freetext":
        vis_ev = [
            EvidenceRef(
                type="photo",
                photo_id=p.photo_id,
                file=photo_map.get(p.photo_id, p.photo_id),
                note=ob.region_note or ob.value,
            )
            for p, ob in vis_hits
        ]
        cl_ev = [
            EvidenceRef(
                type=c.source_type,
                segment_index=c.segment_index,
                time_seconds=c.time_seconds,
                speaker=c.speaker,
                quote=c.quote,
            )
            for c in claim_hits
        ]
        if pref == "photo" and vis_hits:
            best_p, best_ob = max(vis_hits, key=lambda x: x[1].confidence)
            usable = best_p.quality.usable and best_ob.confidence >= 0.55
            return FilledItem(
                item_id=item.id,
                item_type="Freetext",
                title=item.title,
                value=best_ob.value,
                status="filled" if usable else "needs_human",
                confidence=best_ob.confidence,
                evidence=vis_ev + cl_ev,
                note=None if usable else "Low visual confidence or poor photo quality — verify manually.",
            )
        if claim_hits:
            last_c = claim_hits[-1]
            return FilledItem(
                item_id=item.id,
                item_type="Freetext",
                title=item.title,
                value=last_c.value,
                status="needs_human" if last_c.hedged and not vis_hits else "filled",
                confidence=0.7 if last_c.hedged else 0.9,
                evidence=cl_ev + vis_ev,
            )
        best_p, best_ob = max(vis_hits, key=lambda x: x[1].confidence)
        return FilledItem(
            item_id=item.id,
            item_type="Freetext",
            title=item.title,
            value=best_ob.value,
            status="filled" if best_p.quality.usable else "needs_human",
            confidence=best_ob.confidence,
            evidence=vis_ev,
        )

    # Radio or Checkbox
    photo_parts: dict[str, str] = {}
    photo_ev: list[EvidenceRef] = []
    max_vis_conf = 0.0
    only_unusable_photo = bool(vis_hits) and all(not p.quality.usable for p, _ in vis_hits)
    for p, ob in vis_hits:
        pid, ptext = _match_part_id(item.parts, ob.part_id, ob.value)
        if pid and ptext:
            photo_parts[pid] = ptext
            max_vis_conf = max(max_vis_conf, ob.confidence)
            photo_ev.append(
                EvidenceRef(
                    type="photo",
                    photo_id=p.photo_id,
                    file=photo_map.get(p.photo_id, p.photo_id),
                    note=ob.region_note or ptext,
                )
            )

    claim_parts: dict[str, str] = {}
    claim_ev: list[EvidenceRef] = []
    all_hedged = bool(claim_hits) and all(c.hedged for c in claim_hits)
    # Process in chronological order; for Radio, later self-corrections overwrite earlier casual guesses
    for c in claim_hits:
        pid, ptext = _match_part_id(item.parts, c.part_id, c.value)
        if pid and ptext:
            if item.type == "Radio":
                claim_parts = {pid: ptext}
                claim_ev = []
            else:
                claim_parts[pid] = ptext
            claim_ev.append(
                EvidenceRef(
                    type=c.source_type,
                    segment_index=c.segment_index,
                    time_seconds=c.time_seconds,
                    speaker=c.speaker,
                    quote=c.quote,
                )
            )

    if not photo_parts and not claim_parts:
        return FilledItem(
            item_id=item.id,
            item_type=item.type,
            title=item.title,
            value=[] if item.type == "Checkbox" else None,
            status="missing",
            note=f"Evidence did not match valid options for '{item.title}'.",
        )

    # Multiple photos disagreeing on a Radio item with no single dominant option
    if item.type == "Radio" and len(photo_parts) > 1 and not claim_parts:
        first_id, first_txt = next(iter(photo_parts.items()))
        return FilledItem(
            item_id=item.id,
            item_type="Radio",
            title=item.title,
            value=first_txt,
            selected_part_ids=[first_id],
            status="needs_human",
            confidence=max_vis_conf,
            evidence=photo_ev,
            note="Multiple photos suggest different options — please confirm.",
        )

    # Both photo and transcript present -> check agreement vs conflict
    if photo_parts and claim_parts:
        if set(photo_parts.keys()) == set(claim_parts.keys()):
            chosen = photo_parts
            return FilledItem(
                item_id=item.id,
                item_type=item.type,
                title=item.title,
                value=list(chosen.values()) if item.type == "Checkbox" else next(iter(chosen.values())),
                selected_part_ids=list(chosen.keys()),
                status="filled",
                confidence=max(max_vis_conf, 0.9),
                evidence=photo_ev + claim_ev,
            )
        # Disagreement -> Conflict! Pre-fill from source_pref
        chosen = photo_parts if pref == "photo" else claim_parts
        p_val = list(photo_parts.values()) if item.type == "Checkbox" else next(iter(photo_parts.values()))
        t_val = list(claim_parts.values()) if item.type == "Checkbox" else next(iter(claim_parts.values()))
        return FilledItem(
            item_id=item.id,
            item_type=item.type,
            title=item.title,
            value=list(chosen.values()) if item.type == "Checkbox" else next(iter(chosen.values())),
            selected_part_ids=list(chosen.keys()),
            status="conflict",
            confidence=max_vis_conf if pref == "photo" else 0.85,
            evidence=photo_ev + claim_ev,
            photo_candidate=p_val,
            transcript_candidate=t_val,
            note=f"Photo shows '{p_val}', while conversation states '{t_val}'. Pre-filled using {pref} precedence.",
        )

    # Single source only
    if photo_parts:
        if item.type == "Radio" and len(photo_parts) > 1:
            first_id = list(photo_parts.keys())[0]
            photo_parts = {first_id: photo_parts[first_id]}
        low_q = only_unusable_photo or max_vis_conf < 0.55
        return FilledItem(
            item_id=item.id,
            item_type=item.type,
            title=item.title,
            value=list(photo_parts.values()) if item.type == "Checkbox" else next(iter(photo_parts.values())),
            selected_part_ids=list(photo_parts.keys()),
            status="needs_human" if low_q else "filled",
            confidence=max_vis_conf,
            evidence=photo_ev,
            note="Photo quality or visual confidence is low — please verify." if low_q else None,
        )

    # Transcript/voice/email only
    return FilledItem(
        item_id=item.id,
        item_type=item.type,
        title=item.title,
        value=list(claim_parts.values()) if item.type == "Checkbox" else next(iter(claim_parts.values())),
        selected_part_ids=list(claim_parts.keys()),
        status="needs_human" if all_hedged else "filled",
        confidence=0.65 if all_hedged else 0.88,
        evidence=claim_ev,
        note="Speaker sounded uncertain — confirm value." if all_hedged else None,
    )


def _sync_override_part_ids(item: ChecklistItem, ov: FilledItem) -> FilledItem:
    if ov.selected_part_ids or item.type not in ("Radio", "Checkbox") or ov.value is None:
        return ov
    vals = ov.value if isinstance(ov.value, list) else [ov.value]
    pids: list[str] = []
    for v in vals:
        pid, _ = _match_part_id(item.parts, None, str(v))
        if pid:
            pids.append(pid)
    return ov.model_copy(update={"selected_part_ids": pids, "item_id": item.id, "item_type": item.type})


def reconcile_checklist(
    checklist: ReonicChecklist,
    photo_obs: dict[str, PhotoObservation],
    stage2: Stage2Extraction,
    photo_map: dict[str, str],
    human_overrides: dict[str, FilledItem],
) -> tuple[dict[str, FilledItem], list[str]]:
    items: dict[str, FilledItem] = {}
    visible_ids: list[str] = []
    visible_set: set[str] = set()

    for block in checklist.blocks:
        if not is_condition_met(block.conditionalAction, items, visible_set):
            continue
        for seg in block.segments:
            if not is_condition_met(seg.conditionalAction, items, visible_set):
                continue
            for item in seg.items:
                if not is_condition_met(item.conditionalAction, items, visible_set):
                    continue
                visible_ids.append(item.id)
                visible_set.add(item.id)

                if item.type in DISPLAY_ONLY_TYPES:
                    continue

                if item.id in human_overrides:
                    items[item.id] = _sync_override_part_ids(item, human_overrides[item.id])
                    continue

                if item.type == "Signature":
                    items[item.id] = FilledItem(
                        item_id=item.id,
                        item_type="Signature",
                        title=item.title,
                        value=None,
                        status="missing",
                        note=f"Awaiting {item.signingPersonType or 'human'} signature on device.",
                    )
                elif _is_photo_quality_item(item):
                    items[item.id] = _fill_photo_quality_item(item, photo_obs, photo_map)
                elif item.type == "Image":
                    items[item.id] = _reconcile_image_item(item, photo_obs, stage2.photo_promises, photo_map)
                else:
                    items[item.id] = _reconcile_choice_or_text_item(item, photo_obs, stage2.claims, photo_map)

    return items, visible_ids


HAZARD_RULES: list[tuple[str, set[str], str, str]] = [
    (
        "possible_asbestos",
        {"asbestos_corrugated_cement"},
        "high",
        "Possible asbestos roof: corrugated fibre-cement panels detected. Drilling/mounting prohibited without TRGS 519 clearance.",
    ),
    (
        "meter_cabinet_replacement",
        {"screw_fuses", "wooden_meter_board", "no_free_meter_space"},
        "high",
        "Outdated meter cabinet (screw fuses, wooden board, or no spare meter bay): full VDE-AR-N 4100 cabinet replacement likely needed.",
    ),
    (
        "r290_safety_zone",
        {"r290_shaft_or_window_within_1m"},
        "high",
        "R290 propane protective zone risk: outdoor heat pump area is within 1 m of a basement window, drain, or shaft.",
    ),
    (
        "main_fuse_unknown",
        {"closed_connection_box", "unreadable_meter_or_nameplate"},
        "medium",
        "Service connection box closed or nameplate unreadable: verify main fuse rating / boiler nameplate before final sizing.",
    ),
    (
        "tight_indoor_access",
        {"narrow_passage_or_low_ceiling"},
        "medium",
        "Tight cellar passage or low ceiling (<2.10 m): standard buffer cylinder may not stand upright; plan low-height tank.",
    ),
    (
        "neighbour_noise_distance",
        {"neighbour_under_5m"},
        "medium",
        "Outdoor heat pump < 5 m from neighbouring building/window: check TA Lärm acoustic setback.",
    ),
    (
        "scaffolding_blocked",
        {"scaffolding_blocked"},
        "medium",
        "Scaffolding setup obstructed (conservatory, slope, or narrow passage): special bridging required.",
    ),
    (
        "oil_tank_decommissioning",
        {"oil_tank_disposal_needed"},
        "medium",
        "Existing oil tanks on site: include certified oil pump-out, tank cleaning, and disposal in offer.",
    ),
    (
        "roof_obstacles_shading",
        {"roof_obstacles_or_shading"},
        "low",
        "Roof obstacles (chimney, dormers, skylights) or tree shading reduce usable PV module area.",
    ),
    (
        "existing_energy_systems",
        {"existing_pv_or_balcony_solar", "existing_solar_thermal"},
        "low",
        "Existing solar thermal or PV / plug-in balcony solar present: account for collector removal or grid-operator meter registration.",
    ),
]

LEVEL_ORDER = {"high": 0, "medium": 1, "low": 2}


def evaluate_hazards(
    checklist: ReonicChecklist,
    photo_obs: dict[str, PhotoObservation],
    stage2: Stage2Extraction,
    items: dict[str, FilledItem],
    visible_ids: list[str],
    photo_map: dict[str, str],
) -> list[Flag]:
    cue_ev: dict[str, list[EvidenceRef]] = {}
    for p in photo_obs.values():
        for cue in p.hazard_cues:
            cue_ev.setdefault(cue, []).append(
                EvidenceRef(
                    type="photo",
                    photo_id=p.photo_id,
                    file=photo_map.get(p.photo_id, p.photo_id),
                    note=p.summary or cue,
                )
            )
    for cue in stage2.transcript_hazards:
        cue_ev.setdefault(cue, []).append(EvidenceRef(type="transcript", note=f"Noted in conversation: {cue}"))

    flags: list[Flag] = []
    for rule_id, trigger_cues, level, text in HAZARD_RULES:
        ev: list[EvidenceRef] = []
        for tc in trigger_cues:
            ev.extend(cue_ev.get(tc, []))
        if ev:
            flags.append(Flag(level=level, rule_id=rule_id, text=text, evidence=ev))

    # Check hot-water tank missing for heat pump based on filled items
    for item_id in visible_ids:
        fi = items.get(item_id)
        if not fi:
            continue
        if "hot water" in fi.title.lower() and isinstance(fi.value, list):
            if any("instantaneous" in v.lower() for v in fi.value) and not any("tank" in v.lower() for v in fi.value):
                flags.append(
                    Flag(
                        level="medium",
                        rule_id="new_hot_water_tank_needed",
                        text="No hot water storage tank present (instantaneous heater only): heat pump requires adding a hot-water cylinder.",
                        evidence=fi.evidence,
                    )
                )
        if "neighbour" in fi.title.lower() and fi.value == "< 5 m":
            if not any(f.rule_id == "neighbour_noise_distance" for f in flags):
                flags.append(
                    Flag(
                        level="medium",
                        rule_id="neighbour_noise_distance",
                        text="Outdoor heat pump < 5 m from neighbouring building: check TA Lärm acoustic setback.",
                        evidence=fi.evidence,
                    )
                )

    # Retake photo flag if any uploaded photo is unusable
    bad_photos = [
        EvidenceRef(
            type="photo",
            photo_id=p.photo_id,
            file=photo_map.get(p.photo_id, p.photo_id),
            note="Unusable photo (glare, dark, blur, or finger/obstruction)",
        )
        for p in photo_obs.values()
        if not p.quality.usable
    ]
    if bad_photos:
        flags.append(
            Flag(
                level="medium",
                rule_id="retake_photo",
                text=f"{len(bad_photos)} uploaded photo(s) have glare, blur, darkness, or obstruction — retake recommended.",
                evidence=bad_photos,
            )
        )

    # Open catch-all for unseen / OOD physical or regulatory blockers
    for p in photo_obs.values():
        if p.unlisted_hazard and p.unlisted_hazard.strip():
            flags.append(
                Flag(
                    level="high",
                    rule_id="unlisted_blocker",
                    text=p.unlisted_hazard.strip(),
                    evidence=[
                        EvidenceRef(
                            type="photo",
                            photo_id=p.photo_id,
                            file=photo_map.get(p.photo_id, p.photo_id),
                            note=p.unlisted_hazard.strip(),
                        )
                    ],
                )
            )
    if stage2.unlisted_transcript_hazard and stage2.unlisted_transcript_hazard.strip():
        flags.append(
            Flag(
                level="high",
                rule_id="unlisted_transcript_blocker",
                text=stage2.unlisted_transcript_hazard.strip(),
                evidence=[EvidenceRef(type="transcript", note=stage2.unlisted_transcript_hazard.strip())],
            )
        )

    flags.sort(key=lambda f: LEVEL_ORDER[f.level])
    return flags


def check_export_gate(
    checklist: ReonicChecklist,
    items: dict[str, FilledItem],
    visible_ids: list[str],
) -> ExportGate:
    vis_set = set(visible_ids)
    blockers: list[str] = []
    pending_sigs: list[str] = []

    for block in checklist.blocks:
        for seg in block.segments:
            for item in seg.items:
                if item.id not in vis_set or item.type in DISPLAY_ONLY_TYPES:
                    continue
                if item.type == "Signature":
                    if item.required:
                        pending_sigs.append(item.id)
                    continue
                fi = items.get(item.id)
                if not fi:
                    continue
                if fi.status in ("conflict", "needs_human"):
                    blockers.append(item.id)
                elif fi.status == "missing":
                    if item.type in ("Radio", "Freetext") and item.required:
                        blockers.append(item.id)
                    elif item.type == "Checkbox":
                        req_pids = {p.id for p in item.checkbox_parts() if p.required}
                        if req_pids - set(fi.selected_part_ids):
                            blockers.append(item.id)
                    elif item.type == "Image":
                        if any(p.required and p.status != "filled" for p in fi.image_parts.values()):
                            blockers.append(item.id)

    return ExportGate(ready=len(blockers) == 0, blocking_items=blockers, pending_signatures=pending_sigs)


BLOCKER_COST_MAP: dict[str, tuple[str, int]] = {
    "possible_asbestos": ("Asbestos Roof Remediation", 4000),
    "meter_cabinet_replacement": ("VDE Meter Cabinet Upgrade", 3500),
    "r290_safety_zone": ("R290 Safety Relocation", 1800),
    "scaffolding_blocked": ("Special Bridging Scaffolding", 1200),
    "oil_tank_decommissioning": ("Certified Oil Tank Disposal", 2200),
    "tight_indoor_access": ("Low-Height Buffer Cylinder", 950),
    "neighbour_noise_distance": ("Acoustic Hood / Setback", 1100),
    "new_hot_water_tank_needed": ("Hot Water Storage Tank", 1600),
    "main_fuse_unknown": ("Utility Fuse Re-Inspection", 450),
    "unlisted_blocker": ("Site / Permit Blocker", 2500),
    "unlisted_transcript_blocker": ("Site / Permit Blocker", 2500),
}

CUSTOMER_FRIENDLY_FLAG: dict[str, str] = {
    "possible_asbestos": "Your roof panels may contain older fibre-cement. We will arrange a quick safety check before any mounting work.",
    "meter_cabinet_replacement": "Your electrical meter cabinet needs a modern safety upgrade to support solar and heat-pump loads.",
    "r290_safety_zone": "We will position the outdoor heat pump safely away from basement windows and drains.",
    "scaffolding_blocked": "A conservatory or narrow path means we will plan tailored scaffolding access for your roof.",
    "oil_tank_decommissioning": "We will include certified oil tank removal and disposal in your complete offer.",
    "tight_indoor_access": "Because of cellar clearance, we will select a compact hot-water tank that fits smoothly.",
    "neighbour_noise_distance": "We will include quiet-mode placement to keep outdoor sound levels comfortable for neighbours.",
    "new_hot_water_tank_needed": "Your home currently uses an instantaneous heater, so we will include a modern hot-water storage tank.",
    "main_fuse_unknown": "We will confirm your main electrical fuse rating so your grid connection is sized accurately.",
}


def compute_visit_analytics(
    checklist: ReonicChecklist,
    state: Any,
    benchmark: dict[str, Any] | None = None,
    clickstack_configured: bool = False,
) -> dict[str, Any]:
    vis_set = set(state.visible_item_ids)
    fillable = [
        fi
        for iid, fi in state.items.items()
        if iid in vis_set and fi.item_type not in ("Signature",)
    ]
    filled_items = [fi for fi in fillable if fi.status == "filled"]
    conflicts = [fi for fi in fillable if fi.status == "conflict"]
    missing_items = [fi for fi in fillable if fi.status == "missing"]
    needs_human = [fi for fi in fillable if fi.status == "needs_human"]

    photos_sorted = sum(
        1
        for p in state.photo_observations.values()
        if p.slot_matches
    )
    total_photos = len(state.photo_map)
    usable_photos = sum(1 for p in state.photo_observations.values() if p.quality.usable)
    photo_quality_pct = round((usable_photos / max(len(state.photo_observations), 1)) * 100) if state.photo_observations else 100

    camera_roll_saves = 0
    for fi in fillable:
        if fi.item_type == "Image":
            camera_roll_saves += sum(1 for p in fi.image_parts.values() if p.status == "missing" and p.promised_in_transcript)

    blocker_cost_items: list[dict[str, Any]] = []
    seen_labels: set[str] = set()
    for fl in state.flags:
        if fl.rule_id in BLOCKER_COST_MAP:
            label, eur = BLOCKER_COST_MAP[fl.rule_id]
            if label not in seen_labels:
                seen_labels.add(label)
                blocker_cost_items.append({"label": label, "eur": eur, "level": fl.level, "rule_id": fl.rule_id})
    total_blocker_eur = sum(b["eur"] for b in blocker_cost_items)

    # Time saved: ~1.5 min per auto-filled item + 1 min per sorted photo + 4 min per caught conflict
    minutes_saved = round(len(filled_items) * 1.5 + photos_sorted * 1.0 + len(conflicts) * 4.0)

    # Customer-friendly confirmed facts (non-image, non-quality, clean value)
    confirmed_facts: list[dict[str, str]] = []
    for fi in filled_items:
        if fi.item_type == "Image" or "photo quality" in fi.title.lower():
            continue
        if fi.value is None or fi.value == "" or fi.value == []:
            continue
        val_str = ", ".join(fi.value) if isinstance(fi.value, list) else str(fi.value)
        confirmed_facts.append({"label": fi.title, "value": val_str})
        if len(confirmed_facts) >= 6:
            break

    transparent_findings: list[str] = []
    for fl in state.flags:
        if fl.level in ("high", "medium"):
            friendly = CUSTOMER_FRIENDLY_FLAG.get(fl.rule_id)
            if friendly and friendly not in transparent_findings:
                transparent_findings.append(friendly)
            elif fl.rule_id in ("unlisted_blocker", "unlisted_transcript_blocker"):
                transparent_findings.append(f"Special site note to plan ahead: {fl.text}")

    next_steps: list[str] = []
    if conflicts:
        next_steps.append(f"Your consultant is double-checking {len(conflicts)} detail(s) from your visit notes.")
    if missing_items:
        next_steps.append("We may request 1–2 quick follow-up photos by SMS so we don't need a second visit.")
    next_steps.append("Once confirmed, our engineering team will send your tailored solar & heating proposal.")

    # Source provenance breakdown for Final Analysis
    src_counts = {"photo": 0, "transcript": 0, "voice_or_email": 0, "human": 0, "missing": 0}
    conf_vals: list[float] = []
    for fi in fillable:
        if fi.status == "missing":
            src_counts["missing"] += 1
            continue
        conf_vals.append(fi.confidence)
        ev_types = {e.type for e in fi.evidence}
        if "human_override" in ev_types or fi.item_id in state.human_overrides:
            src_counts["human"] += 1
        elif "voice_note" in ev_types or "email" in ev_types:
            src_counts["voice_or_email"] += 1
        elif "photo" in ev_types:
            src_counts["photo"] += 1
        elif "transcript" in ev_types:
            src_counts["transcript"] += 1
        else:
            src_counts["human"] += 1

    avg_conf = round((sum(conf_vals) / len(conf_vals)) * 100) if conf_vals else 0

    return {
        "installer": {
            "estimated_minutes_saved": minutes_saved,
            "auto_filled_count": len(filled_items),
            "total_fillable": len(fillable),
            "photos_sorted_count": photos_sorted,
            "total_photos": total_photos,
            "conflicts_caught": len(conflicts),
            "needs_human_count": len(needs_human),
            "missing_count": len(missing_items),
            "camera_roll_saves": camera_roll_saves,
            "blocker_cost_items": blocker_cost_items,
            "estimated_blocker_savings_eur": total_blocker_eur,
            "photo_quality_pct": photo_quality_pct,
            "export_ready": state.export_gate.ready,
            "blocking_count": len(state.export_gate.blocking_items),
        },
        "customer": {
            "visit_title": state.title,
            "arrival_verified": state.arrival_verified,
            "confirmed_home_facts": confirmed_facts,
            "transparent_findings": transparent_findings or ["Your site looks straightforward with no major surprises flagged."],
            "next_steps": next_steps,
            "homeowner_phone": state.homeowner_phone,
        },
        "final_analysis": {
            "source_breakdown": src_counts,
            "avg_confidence_pct": avg_conf,
            "benchmark": benchmark,
            "clickstack_configured": clickstack_configured,
            "checklist_name": checklist.name or state.checklist_id,
        },
    }


def _esc_svg(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def build_f13_diagram_spec(kind: str, state: Any, analytics: dict[str, Any]) -> tuple[str, str]:
    """Generate crisp, live data-driven SVG charts directly from visit state (0 ms, no external diagram script)."""
    if kind == "installer":
        items = analytics["installer"]["blocker_cost_items"] or [
            {"label": "Standard Site Prep", "eur": 500, "level": "low"},
            {"label": "Return Visit Avoided", "eur": 350, "level": "low"},
        ]
        total_eur = sum(b["eur"] for b in items)
        max_v = max((b["eur"] for b in items), default=1000) or 1000
        rows_h = max(250, 96 + len(items[:5]) * 46)
        bars = []
        for idx, b in enumerate(items[:5]):
            y = 76 + idx * 46
            w = max(56, int((b["eur"] / max_v) * 260))
            is_hi = b.get("level") == "high"
            col = "#dc2626" if is_hi else "#d97706" if b.get("level") == "medium" else "#059669"
            bg = "#fef2f2" if is_hi else "#fffbeb" if b.get("level") == "medium" else "#ecfdf5"
            tag = "HIGH" if is_hi else "MED" if b.get("level") == "medium" else "INFO"
            bars.append(
                f'<rect x="18" y="{y-4}" width="584" height="36" rx="9" fill="{bg}" opacity="0.65"/>'
                f'<text x="30" y="{y+18}" font-family="Inter,system-ui,sans-serif" font-size="13" font-weight="600" fill="#0f172a">{_esc_svg(b["label"])}</text>'
                f'<rect x="242" y="{y+4}" width="260" height="18" rx="9" fill="#e2e8f0"/>'
                f'<rect x="242" y="{y+4}" width="{w}" height="18" rx="9" fill="{col}"/>'
                f'<text x="514" y="{y+18}" font-family="Inter,system-ui,sans-serif" font-size="13" font-weight="700" fill="#0f172a">€{b["eur"]:,}</text>'
                f'<text x="572" y="{y+17}" font-family="Inter,system-ui,sans-serif" font-size="10" font-weight="700" fill="{col}">{tag}</text>'
            )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 {rows_h}" width="620" height="{rows_h}">'
            f'<rect width="620" height="{rows_h}" rx="14" fill="#ffffff"/>'
            '<text x="20" y="32" font-family="Inter,system-ui,sans-serif" font-size="15" font-weight="700" fill="#0f172a">'
            'Avoided Installation-Day Cost Surprises</text>'
            '<text x="20" y="52" font-family="Inter,system-ui,sans-serif" font-size="12" fill="#64748b">'
            'Live risk valuation from Gemini Vision + Deterministic Hazard Engine</text>'
            f'<rect x="466" y="14" width="136" height="34" rx="10" fill="#ecfdf5" stroke="#a7f3d0"/>'
            f'<text x="534" y="36" text-anchor="middle" font-family="Inter,system-ui,sans-serif" font-size="15" font-weight="800" fill="#047857">€{total_eur:,} saved</text>'
            + "".join(bars)
            + "</svg>"
        )
        return "native_installer_risk_bars", svg

    if kind == "customer":
        flags_ids = {f.rule_id for f in state.flags}
        roof_sub = "Safety Check (TRGS 519)" if "possible_asbestos" in flags_ids else "Roof Verified"
        cab_sub = "VDE 4100 Upgrade" if "meter_cabinet_replacement" in flags_ids else "Grid Ready"
        hw_sub = "Fixed Offer & Sizing"
        inst_sub = "Zero Surprises"
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 660 236" width="660" height="236">'
            '<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            '<path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8"/></marker></defs>'
            '<rect width="660" height="236" rx="14" fill="#ffffff"/>'
            '<text x="22" y="32" font-family="Inter,system-ui,sans-serif" font-size="15" font-weight="700" fill="#0f172a">'
            'Your Home Energy Upgrade Roadmap</text>'
            '<text x="22" y="51" font-family="Inter,system-ui,sans-serif" font-size="12" fill="#64748b">'
            'Tailored automatically from your site visit photos, conversation, and voice measurements</text>'
            '<g font-family="Inter,system-ui,sans-serif" text-anchor="middle">'
            '<rect x="20" y="76" width="138" height="122" rx="14" fill="#ecfdf5" stroke="#10b981" stroke-width="1.6"/>'
            '<circle cx="89" cy="106" r="16" fill="#059669"/><text x="89" y="111" font-size="13" font-weight="700" fill="#fff">1</text>'
            '<text x="89" y="144" font-size="13" font-weight="700" fill="#065f46">Roof &amp; Solar</text>'
            f'<text x="89" y="164" font-size="10.5" font-weight="600" fill="#047857">{_esc_svg(roof_sub)}</text>'
            '<text x="89" y="182" font-size="10" fill="#64748b">Gemini Vision</text>'
            '<line x1="160" y1="137" x2="180" y2="137" stroke="#94a3b8" stroke-width="2" marker-end="url(#arr)"/>'
            '<rect x="184" y="76" width="138" height="122" rx="14" fill="#eff6ff" stroke="#3b82f6" stroke-width="1.6"/>'
            '<circle cx="253" cy="106" r="16" fill="#2563eb"/><text x="253" y="111" font-size="13" font-weight="700" fill="#fff">2</text>'
            '<text x="253" y="144" font-size="13" font-weight="700" fill="#1e3a8a">Meter &amp; Grid</text>'
            f'<text x="253" y="164" font-size="10.5" font-weight="600" fill="#1d4ed8">{_esc_svg(cab_sub)}</text>'
            '<text x="253" y="182" font-size="10" fill="#64748b">Tavily Compliance</text>'
            '<line x1="324" y1="137" x2="344" y2="137" stroke="#94a3b8" stroke-width="2" marker-end="url(#arr)"/>'
            '<rect x="348" y="76" width="138" height="122" rx="14" fill="#f5f3ff" stroke="#8b5cf6" stroke-width="1.6"/>'
            '<circle cx="417" cy="106" r="16" fill="#7c3aed"/><text x="417" y="111" font-size="13" font-weight="700" fill="#fff">3</text>'
            '<text x="417" y="144" font-size="13" font-weight="700" fill="#4c1d95">Proposal</text>'
            f'<text x="417" y="164" font-size="10.5" font-weight="600" fill="#6d28d9">{_esc_svg(hw_sub)}</text>'
            '<text x="417" y="182" font-size="10" fill="#64748b">Speech + Voice</text>'
            '<line x1="488" y1="137" x2="508" y2="137" stroke="#94a3b8" stroke-width="2" marker-end="url(#arr)"/>'
            '<rect x="512" y="76" width="128" height="122" rx="14" fill="#ecfdf5" stroke="#059669" stroke-width="2"/>'
            '<circle cx="576" cy="106" r="16" fill="#047857"/><text x="576" y="111" font-size="13" font-weight="700" fill="#fff">✓</text>'
            '<text x="576" y="144" font-size="13" font-weight="700" fill="#064e3b">Install Day</text>'
            f'<text x="576" y="164" font-size="10.5" font-weight="600" fill="#047857">{_esc_svg(inst_sub)}</text>'
            '<text x="576" y="182" font-size="10" fill="#64748b">Reonic Certified</text>'
            '</g></svg>'
        )
        return "native_customer_roadmap", svg

    # final_analysis — true proportional multi-segment SVG Donut Chart
    sb = analytics["final_analysis"]["source_breakdown"]
    entries = [
        ("Gemini Vision (Photos)", sb["photo"], "#059669"),
        ("Customer Speech", sb["transcript"], "#2563eb"),
        ("Gradium STT / Email", sb["voice_or_email"], "#7c3aed"),
        ("Human Confirmed", sb["human"], "#0ea5e9"),
        ("Missing", sb["missing"], "#cbd5e1"),
    ]
    total = max(sum(v for _, v, _ in entries), 1)
    r = 72.0
    circ = 2.0 * 3.14159265 * r
    arcs = []
    offset_acc = 0.0
    for _, val, col in entries:
        if val <= 0:
            continue
        seg_len = (val / total) * circ
        arcs.append(
            f'<circle cx="145" cy="145" r="{r:.0f}" fill="none" stroke="{col}" stroke-width="26" '
            f'stroke-dasharray="{seg_len:.2f} {circ - seg_len:.2f}" '
            f'stroke-dashoffset="{-offset_acc:.2f}" transform="rotate(-90 145 145)"/>'
        )
        offset_acc += seg_len

    legend = []
    for idx, (lbl, val, col) in enumerate(entries):
        y = 78 + idx * 32
        pct = round((val / total) * 100)
        legend.append(
            f'<rect x="285" y="{y-11}" width="14" height="14" rx="4" fill="{col}"/>'
            f'<text x="308" y="{y}" font-family="Inter,system-ui,sans-serif" font-size="13" font-weight="600" fill="#1e293b">{_esc_svg(lbl)}</text>'
            f'<text x="536" y="{y}" text-anchor="end" font-family="Inter,system-ui,sans-serif" font-size="13" font-weight="700" fill="#0f172a">{val} ({pct}%)</text>'
        )
    filled_pct = round(((total - sb["missing"]) / total) * 100)
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 560 256" width="560" height="256">'
        '<rect width="560" height="256" rx="14" fill="#ffffff"/>'
        '<text x="22" y="32" font-family="Inter,system-ui,sans-serif" font-size="15" font-weight="700" fill="#0f172a">'
        'Live Evidence Provenance by AI Partner</text>'
        f'<circle cx="145" cy="145" r="{r:.0f}" fill="none" stroke="#f1f5f9" stroke-width="26"/>'
        + "".join(arcs)
        + f'<text x="145" y="141" text-anchor="middle" font-family="Inter,system-ui,sans-serif" font-size="26" font-weight="800" fill="#0f172a">{filled_pct}%</text>'
        + '<text x="145" y="161" text-anchor="middle" font-family="Inter,system-ui,sans-serif" font-size="11" font-weight="600" fill="#64748b">evidence backed</text>'
        + "".join(legend)
        + "</svg>"
    )
    return "native_evidence_donut", svg


def render_reonic_report_html(
    checklist: ReonicChecklist,
    state: Any,
    analytics: dict[str, Any],
    diagrams: dict[str, str],
    auto_print: bool = False,
) -> str:
    """Render a standalone, print-ready HTML site visit report (with inline F13 SVGs and optional PDF print)."""
    ins = analytics["installer"]
    cust = analytics["customer"]
    vis = set(state.visible_item_ids)

    flags_html = ""
    if state.flags:
        rows = []
        for f in state.flags:
            col = "#dc2626" if f.level == "high" else "#d97706" if f.level == "medium" else "#2563eb"
            ack = ' <span class="pill green">✓ Acknowledged</span>' if getattr(f, "acknowledged", False) else ""
            cit = (
                f' · <a href="{_esc_svg(f.citation_url)}" target="_blank">{_esc_svg(f.citation_title or "Regulatory source")}</a>'
                if f.citation_url
                else ""
            )
            rows.append(
                f'<div class="flag-row" style="border-left-color:{col}">'
                f'<div><strong>{_esc_svg(f.rule_id.replace("_", " ").upper())}</strong> '
                f'<span class="pill" style="color:{col};border-color:{col}">{_esc_svg(f.level.upper())}</span>{ack}</div>'
                f'<div class="muted">{_esc_svg(f.text)}{cit}</div></div>'
            )
        flags_html = f'<section><h2>Site Hazards &amp; Compliance Flags</h2>{"".join(rows)}</section>'

    blocks_html = []
    for b in checklist.blocks:
        item_rows = []
        for seg in b.segments:
            for item in seg.items:
                if item.id not in vis or item.type in DISPLAY_ONLY_TYPES:
                    continue
                fi = state.items.get(item.id)
                if not fi:
                    continue
                if fi.item_type == "Image" and isinstance(fi.value, list):
                    val_str = ", ".join(v.rsplit("/", 1)[-1] for v in fi.value) if fi.value else "—"
                else:
                    val_str = ", ".join(fi.value) if isinstance(fi.value, list) else (str(fi.value) if fi.value is not None else "—")
                ev_str = "; ".join(
                    (f"Photo: {(e.file or '').rsplit('/', 1)[-1]}" if e.type == "photo" else f"Quote: {e.quote or e.note or e.type}")
                    for e in fi.evidence[:2]
                )
                st_cls = "green" if fi.status == "filled" else "amber" if fi.status in ("conflict", "needs_human") else ""
                item_rows.append(
                    f"<tr><td><strong>{_esc_svg(item.title)}</strong><div class='small'>{_esc_svg(item.type)}</div></td>"
                    f"<td>{_esc_svg(val_str)}</td>"
                    f"<td><span class='pill {st_cls}'>{_esc_svg(fi.status)}</span></td>"
                    f"<td class='small'>{_esc_svg(ev_str or fi.note or '')}</td></tr>"
                )
        if item_rows:
            blocks_html.append(
                f"<div class='block'><h3><span class='dot' style='background:{_esc_svg(b.backgroundColor or '#059669')}'></span>"
                f"{_esc_svg(b.name)}</h3>"
                f"<table><colgroup><col style='width:26%'/><col style='width:26%'/><col style='width:12%'/><col style='width:36%'/></colgroup>"
                f"<thead><tr><th>Field</th><th>Value</th><th>Status</th><th>Evidence</th></tr></thead>"
                f"<tbody>{''.join(item_rows)}</tbody></table></div>"
            )

    diag_cards = []
    for key, title in (
        ("installer", "Installer — Avoided Installation-Day Cost Surprises"),
        ("customer", "Customer — Home Energy Upgrade Roadmap"),
        ("final_analysis", "Final Analysis — Live AI Partner Evidence Provenance"),
    ):
        if diagrams.get(key):
            diag_cards.append(f'<div class="svg-card"><h3>{title}</h3>{diagrams[key]}</div>')

    print_script = "<script>window.addEventListener('load', () => setTimeout(() => window.print(), 250));</script>" if auto_print else ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{_esc_svg(state.title)} — Reonic Site Visit Report</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Inter', sans-serif; color: #0f172a; background: #f8fafc; margin: 0; padding: 28px; }}
    .wrap {{ max-width: 980px; margin: 0 auto; background: #fff; border: 1px solid #e2e8f0; border-radius: 16px; padding: 32px; }}
    .top {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; border-bottom: 1px solid #e2e8f0; padding-bottom: 18px; margin-bottom: 22px; }}
    h1 {{ margin: 0 0 6px; font-size: 24px; }}
    h2 {{ font-size: 16px; margin: 24px 0 12px; border-bottom: 1px solid #f1f5f9; padding-bottom: 6px; }}
    h3 {{ font-size: 14px; margin: 0 0 10px; display: flex; align-items: center; gap: 8px; }}
    .muted {{ color: #475569; font-size: 13px; line-height: 1.5; }}
    .small {{ color: #64748b; font-size: 11px; }}
    .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 20px; }}
    .kpi {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 14px; }}
    .kpi .v {{ font-size: 22px; font-weight: 700; margin-top: 4px; color: #059669; }}
    .pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; border: 1px solid #cbd5e1; color: #334155; }}
    .pill.green {{ background: #ecfdf5; border-color: #a7f3d0; color: #047857; }}
    .pill.amber {{ background: #fffbeb; border-color: #fde68a; color: #92400e; }}
    .flag-row {{ border-left: 4px solid #dc2626; background: #fffafa; padding: 10px 14px; border-radius: 8px; margin-bottom: 10px; }}
    .svg-grid {{ display: grid; grid-template-columns: 1fr; gap: 14px; }}
    .svg-card {{ border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px; background: #fff; page-break-inside: avoid; }}
    .svg-card svg {{ width: 100%; height: auto; max-height: 300px; display: block; }}
    .block {{ margin-bottom: 18px; page-break-inside: avoid; }}
    .dot {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; }}
    table {{ width: 100%; table-layout: fixed; border-collapse: collapse; font-size: 13px; }}
    th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: top; overflow-wrap: anywhere; word-break: break-word; line-height: 1.45; }}
    th {{ background: #f8fafc; font-size: 11px; text-transform: uppercase; color: #64748b; }}
    .btn {{ background: #059669; color: #fff; border: none; padding: 9px 16px; border-radius: 9px; font-weight: 600; cursor: pointer; font-size: 13px; }}
    @media print {{ body {{ background: #fff; padding: 0; }} .wrap {{ border: none; padding: 0; }} .no-print {{ display: none !important; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div>
        <h1>{_esc_svg(state.title)}</h1>
        <div class="muted">Reonic Site Visit Copilot Report · Checklist: <strong>{_esc_svg(checklist.name or state.checklist_id)}</strong></div>
        <div style="margin-top:8px;">
          <span class="pill {'green' if state.export_gate.ready else 'amber'}">{'✓ Planner-Ready Export' if state.export_gate.ready else f'Draft ({len(state.export_gate.blocking_items)} open items)'}</span>
          {' <span class="pill green">✓ Arrival Verified (Vonage 2FA)</span>' if cust['arrival_verified'] else ''}
        </div>
      </div>
      <button class="btn no-print" onclick="window.print()">Save as PDF / Print</button>
    </div>

    <div class="kpis">
      <div class="kpi"><div class="small">Admin Time Saved</div><div class="v">~{ins['estimated_minutes_saved']} min</div></div>
      <div class="kpi"><div class="small">Surprise Costs Caught</div><div class="v" style="color:#d97706;">€{ins['estimated_blocker_savings_eur']:,}</div></div>
      <div class="kpi"><div class="small">Auto-Filled Fields</div><div class="v">{ins['auto_filled_count']} / {ins['total_fillable']}</div></div>
      <div class="kpi"><div class="small">Photo Quality Pass</div><div class="v">{ins['photo_quality_pct']}%</div></div>
    </div>

    {flags_html}

    <section>
      <h2>Live Visual Analytics</h2>
      <div class="svg-grid">{''.join(diag_cards)}</div>
    </section>

    <section>
      <h2>Completed Reonic Checklist</h2>
      {''.join(blocks_html)}
    </section>
  </div>
  {print_script}
</body>
</html>"""
