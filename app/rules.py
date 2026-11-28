from __future__ import annotations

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
