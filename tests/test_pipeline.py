from pathlib import Path

import pytest

from app.schemas import (
    Claim,
    ImageSlotMatch,
    ItemVisualObservation,
    PhotoObservation,
    ReonicChecklist,
    ReonicTranscript,
    Stage2Extraction,
    TranscriptSegment,
    VisitState,
)
from app.pipeline import (
    add_email_or_note,
    add_photo_incremental,
    build_missing_sms_draft,
    export_reonic_json,
    override_item_value,
    resolve_item_conflict,
    run_visit_pipeline,
)

ROOT = Path(__file__).resolve().parents[1]


def load_conditional_cl() -> ReonicChecklist:
    return ReonicChecklist.model_validate_json(
        (ROOT / "checklist/examples/pv_express_conditional.en.json").read_text()
    )


@pytest.mark.asyncio
async def test_pipeline_orchestration_conflict_resolution_and_incremental_photo(tmp_path: Path):
    cl = load_conditional_cl()
    img1 = tmp_path / "roof.jpg"
    img1.write_bytes(b"fake-roof-bytes")
    img2 = tmp_path / "hak.jpg"
    img2.write_bytes(b"fake-hak-bytes")

    async def fake_vision(photo_id: str, photo_path: Path, checklist: ReonicChecklist) -> PhotoObservation:
        if photo_path.name == "roof.jpg":
            return PhotoObservation(
                photo_id=photo_id,
                category="roof",
                slot_matches=[
                    ImageSlotMatch(item_id="exp-roof-img", part_id="slot-roof"),
                    ImageSlotMatch(item_id="exp-roof-img", part_id="slot-scaffold"),
                    ImageSlotMatch(item_id="exp-cab-photo", part_id="slot-cab-open"),
                ],
                observations=[
                    ItemVisualObservation(
                        item_id="exp-tile-type", value="Frankfurt pan tile", confidence=0.95
                    ),
                    ItemVisualObservation(item_id="exp-cab-replace", value="Yes", confidence=0.91),
                ],
                hazard_cues=["screw_fuses"],
            )
        return PhotoObservation(
            photo_id=photo_id,
            category="hak",
            slot_matches=[ImageSlotMatch(item_id="exp-cab-photo", part_id="slot-hak")],
        )

    async def fake_claims(transcript: ReonicTranscript, checklist: ReonicChecklist) -> Stage2Extraction:
        claims = [
            Claim(
                item_id="exp-tile-type",
                value="Beaver tail",
                segment_index=0,
                time_seconds=10.0,
                quote="They are beaver tail tiles.",
                speaker="Speaker 2",
            )
        ]
        for idx, seg in enumerate(transcript.segments):
            if "2-3 months" in seg.text.lower():
                claims.append(
                    Claim(
                        item_id="exp-timeline",
                        value="In 2-3 months",
                        segment_index=idx,
                        time_seconds=seg.timeSeconds,
                        quote=seg.text,
                        speaker=seg.speaker,
                        source_type=seg.source_type,
                    )
                )
        return Stage2Extraction(claims=claims)

    async def fake_tavily(query: str) -> tuple[str | None, str | None]:
        return ("VDE-AR-N 4100 Meter Cabinet Standard", "https://www.vde.com/de/fnn/arbeitsgebiete/tar/tar-niederspannung")

    state = VisitState(
        visit_id="test_v1",
        checklist_id="pv_express_conditional.en",
        photo_map={"photo_01": str(img1)},
        transcript=ReonicTranscript(
            meetingName="Test visit",
            segments=[TranscriptSegment(timeSeconds=10.0, speaker="Speaker 2", text="They are beaver tail tiles.")],
        ),
    )

    state = await run_visit_pipeline(
        state, cl, vision_fn=fake_vision, claims_fn=fake_claims, tavily_fn=fake_tavily
    )

    # Conflict on tile type, missing timeline, missing HAK slot, high flag enriched with Tavily
    assert state.items["exp-tile-type"].status == "conflict"
    assert state.items["exp-timeline"].status == "missing"
    assert state.export_gate.ready is False
    assert state.flags[0].citation_url is not None

    # Draft SMS lists missing timeline & missing service connection box photo
    sms_draft = build_missing_sms_draft(state, cl)
    assert "when should the project be carried out" in sms_draft.lower()
    assert "service connection box" in sms_draft.lower()

    # 1) Resolve conflict in 1 click -> chooses photo side
    state = resolve_item_conflict(state, cl, "exp-tile-type", side="photo")
    assert state.items["exp-tile-type"].status == "filled"
    assert state.items["exp-tile-type"].value == "Frankfurt pan tile"

    # 2) Homeowner sends email specifying timeline -> fills exp-timeline
    state = await add_email_or_note(
        state,
        cl,
        text="Hi, we talked it over and want to do it in 2-3 months.",
        source_type="email",
        claims_fn=fake_claims,
    )
    assert state.items["exp-timeline"].status == "filled"
    assert state.items["exp-timeline"].value == "In 2-3 months"

    # 3) Upload missing HAK photo incrementally -> runs vision only on img2 and opens export gate!
    state = await add_photo_incremental(state, cl, img2, vision_fn=fake_vision)
    assert state.export_gate.ready is True

    # 4) Manual override works and export JSON maps photo IDs cleanly
    state = override_item_value(state, cl, "exp-cab-replace", "No")
    exported = export_reonic_json(state)
    assert exported["items"]["exp-cab-replace"]["value"] == "No"
    assert str(img2) in exported["items"]["exp-cab-photo"]["value"]
