from pathlib import Path

from app.schemas import (
    Claim,
    EvidenceRef,
    FilledItem,
    ImageSlotMatch,
    ItemVisualObservation,
    PhotoObservation,
    PhotoQuality,
    ReonicChecklist,
    SpokenPhotoPromise,
    Stage2Extraction,
)
from app.rules import check_export_gate, evaluate_hazards, reconcile_checklist

ROOT = Path(__file__).resolve().parents[1]


def load_official_checklist() -> ReonicChecklist:
    return ReonicChecklist.model_validate_json(
        (ROOT / "data_reonic_big_hack/checklist.example.en.json").read_text()
    )


def load_conditional_checklist() -> ReonicChecklist:
    return ReonicChecklist.model_validate_json(
        (ROOT / "checklist/examples/pv_express_conditional.en.json").read_text()
    )


def test_official_reonic_checklist_parses_and_leaves_unseen_missing():
    cl = load_official_checklist()
    assert cl.type == "h360Offer"
    assert len(cl.blocks) == 4

    items, visible_ids = reconcile_checklist(
        cl,
        photo_obs={},
        stage2=Stage2Extraction(),
        photo_map={},
        human_overrides={},
    )
    # Tile type UUID from checklist.example.en.json
    tile_id = "d9a11fbf-48f0-41ce-a06a-4ff3ad12a64b"
    assert tile_id in visible_ids
    assert items[tile_id].status == "missing"
    assert items[tile_id].value is None

    # Signature UUID from checklist.example.en.json must never be invented
    sig_id = "e0d8bd3b-0d3e-4a17-b804-9d4e11145ecd"
    assert items[sig_id].value is None
    # Title items skipped from filled items dict
    assert "9ad18d00-d779-4868-b1d8-475aca011906" not in items


def test_conditional_action_part_filled_hides_and_shows_block():
    cl = load_conditional_checklist()
    # 1) Only Battery checked -> Wallbox block hidden!
    s2_no_wb = Stage2Extraction(
        claims=[
            Claim(
                item_id="exp-addons",
                part_id="part-battery",
                value="Battery storage",
                segment_index=2,
                time_seconds=12.0,
                quote="Definitely with a battery.",
                speaker="Speaker 2",
            )
        ]
    )
    items_hidden, vis_hidden = reconcile_checklist(cl, {}, s2_no_wb, {}, {})
    assert "exp-wb-notes" not in vis_hidden
    assert "exp-wb-notes" not in items_hidden

    # 2) Wallbox checked -> Wallbox block becomes visible!
    s2_with_wb = Stage2Extraction(
        claims=[
            Claim(
                item_id="exp-addons",
                part_id="part-wallbox",
                value="EV Wallbox",
                segment_index=3,
                time_seconds=18.0,
                quote="Include a wallbox in the garage too.",
                speaker="Speaker 2",
            )
        ]
    )
    items_shown, vis_shown = reconcile_checklist(cl, {}, s2_with_wb, {}, {})
    assert "exp-wb-notes" in vis_shown
    assert items_shown["exp-wb-notes"].status == "missing"


def test_conflict_source_precedence_and_spoken_photo_promise_triage():
    cl = load_official_checklist()
    # Hot water Checkbox UUID & parts in checklist.example.en.json
    hw_id = "b4da743f-5a00-4b3f-b8d5-2a2760ad8a3a"
    tank_part = "9bf40ee2-5231-49c2-af35-8b44eccbd5eb"
    instant_part = "827fc899-04bc-45eb-856c-1256b88c168c"

    # Timeline Radio UUID (customer wish -> transcript should win on conflict)
    tl_id = "9e6950c6-70b7-4121-acb7-f4a348826585"
    tl_asap = "01f71abe-0b92-4e40-ba72-73718b31accf"
    tl_6_12 = "703659f7-a411-414d-aa77-d3861a39a194"

    # Heating system Image UUID with 2 parts: boiler (uploaded) vs nameplate (promised in speech, missing!)
    heat_img_id = "1c1070c9-1532-4fcd-bc3c-a12f0ea383b0"
    boiler_part = "a154952f-5a94-4b6b-b528-904b8e5683f7"
    nameplate_part = "02baa8c8-cfca-40e3-a872-f7e2c1b1221e"

    photos = {
        "photo_01": PhotoObservation(
            photo_id="photo_01",
            category="heating",
            slot_matches=[ImageSlotMatch(item_id=heat_img_id, part_id=boiler_part, confidence=0.95)],
            observations=[
                ItemVisualObservation(
                    item_id=hw_id,
                    part_id=tank_part,
                    value="Hot water storage tank",
                    confidence=0.94,
                    region_note="300L tank beside boiler",
                ),
                ItemVisualObservation(
                    item_id=tl_id,
                    part_id=tl_6_12,
                    value="In 6-12 months",
                    confidence=0.80,
                ),
            ],
        )
    }
    s2 = Stage2Extraction(
        claims=[
            Claim(
                item_id=hw_id,
                part_id=instant_part,
                value="Instantaneous water heater",
                segment_index=14,
                time_seconds=58.0,
                quote="We just have a small heater under the sink.",
                speaker="Speaker 2",
            ),
            Claim(
                item_id=tl_id,
                part_id=tl_asap,
                value="As soon as possible",
                segment_index=10,
                time_seconds=40.0,
                quote="Honestly, as soon as possible.",
                speaker="Speaker 2",
            ),
        ],
        photo_promises=[
            SpokenPhotoPromise(
                item_id=heat_img_id,
                part_id=nameplate_part,
                segment_index=55,
                time_seconds=551.7,
                quote="Let me get a picture of the nameplate on the side.",
            )
        ],
    )
    items, _ = reconcile_checklist(
        cl, photos, s2, {"photo_01": "Images/boiler.jpg"}, {}
    )

    # Physical item conflict -> Photo wins
    assert items[hw_id].status == "conflict"
    assert items[hw_id].value == ["Hot water storage tank"]
    assert {e.type for e in items[hw_id].evidence} == {"photo", "transcript"}

    # Customer wish conflict -> Transcript wins
    assert items[tl_id].status == "conflict"
    assert items[tl_id].value == "As soon as possible"

    # Multi-part Image item: boiler filled, nameplate missing WITH camera-roll hint!
    heat_item = items[heat_img_id]
    assert heat_item.status == "missing"
    assert heat_item.image_parts[boiler_part].status == "filled"
    assert heat_item.image_parts[nameplate_part].status == "missing"
    assert heat_item.image_parts[nameplate_part].promised_in_transcript is True
    assert "camera roll" in (heat_item.image_parts[nameplate_part].note or "").lower()


def test_auto_photo_quality_checkboxes_and_hazards_and_human_override():
    cl = load_official_checklist()
    pq_id = "148134d0-069e-402e-8098-3799af32c279"
    cab_rep_id = "9e18fc3f-02f8-4064-bc94-9179ee9393de"

    photos = {
        "photo_01": PhotoObservation(
            photo_id="photo_01",
            category="meter_cabinet",
            observations=[
                ItemVisualObservation(item_id=cab_rep_id, value="Yes", confidence=0.95)
            ],
            hazard_cues=["screw_fuses", "asbestos_corrugated_cement"],
            quality=PhotoQuality(reflection=True, obstructed=False, too_dark=False, usable=False),
        ),
        "photo_02": PhotoObservation(
            photo_id="photo_02",
            category="facade",
            unlisted_hazard="Heritage monument plaque on front wall.",
        ),
    }
    override = {
        cab_rep_id: FilledItem(
            item_id=cab_rep_id,
            item_type="Radio",
            title="Meter cabinet replacement",
            value="No",
            status="filled",
            confidence=1.0,
            evidence=[EvidenceRef(type="human", note="Electrician verified spare bay")],
        )
    }
    items, vis = reconcile_checklist(cl, photos, Stage2Extraction(), {"photo_01": "m.jpg", "photo_02": "f.jpg"}, override)

    # Human override survives re-run
    assert items[cab_rep_id].value == "No"
    assert items[cab_rep_id].evidence[0].type == "human"

    # Photo quality check Checkbox auto-evaluates: reflection is True, so "No distracting reflections" must NOT be checked,
    # while "Correct brightness" and "No fingers..." ARE checked!
    pq_vals = items[pq_id].value
    assert isinstance(pq_vals, list)
    assert "No distracting reflections" not in pq_vals
    assert "Correct brightness (adjust the brightness settings)" in pq_vals
    assert "No fingers, shadows or other objects in the picture" in pq_vals

    # Hazard rules fire on asbestos, screw fuses, retake photo, and unlisted blocker
    flags = evaluate_hazards(cl, photos, Stage2Extraction(), items, vis, {"photo_01": "m.jpg", "photo_02": "f.jpg"})
    rule_ids = {f.rule_id for f in flags}
    assert "possible_asbestos" in rule_ids
    assert "meter_cabinet_replacement" in rule_ids
    assert "retake_photo" in rule_ids
    assert "unlisted_blocker" in rule_ids


def test_export_gate_ignores_signatures_and_opens_when_required_items_filled():
    cl = load_conditional_checklist()
    photos = {
        "photo_01": PhotoObservation(
            photo_id="photo_01",
            category="all",
            slot_matches=[
                ImageSlotMatch(item_id="exp-roof-img", part_id="slot-roof"),
                ImageSlotMatch(item_id="exp-roof-img", part_id="slot-scaffold"),
                ImageSlotMatch(item_id="exp-cab-photo", part_id="slot-cab-open"),
                ImageSlotMatch(item_id="exp-cab-photo", part_id="slot-hak"),
            ],
            observations=[
                ItemVisualObservation(item_id="exp-tile-type", value="Frankfurt pan tile", confidence=0.95),
                ItemVisualObservation(item_id="exp-cab-replace", value="No", confidence=0.92),
            ],
        )
    }
    s2 = Stage2Extraction(
        claims=[
            Claim(
                item_id="exp-timeline",
                value="In 2-3 months",
                segment_index=4,
                time_seconds=20.0,
                quote="In two to three months.",
                speaker="Speaker 2",
            )
        ]
    )
    items, vis = reconcile_checklist(cl, photos, s2, {"photo_01": "ok.jpg"}, {})
    gate = check_export_gate(cl, items, vis)
    assert gate.ready is True
    assert gate.blocking_items == []
    assert "exp-sig" in gate.pending_signatures
