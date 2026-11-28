from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations import ROOT, generate_nano_banana_pro_image
from app.schemas import ReonicTranscript, TranscriptSegment, VisitState

GEN_DIR = ROOT / "data" / "generated_images"
DATASET_DIR = ROOT / "data" / "dataset"

# Official UUIDs in data_reonic_big_hack/checklist.example.en.json
ID_KW_SIZE = "6c27d96c-a094-4a04-a792-66b929c22029"
ID_SMART_EM = "b5e75f13-f2fc-4213-8877-e749616d3f8e"
ID_TIMELINE = "9e6950c6-70b7-4121-acb7-f4a348826585"
ID_COMPETING = "b9ff8b42-c19f-4c29-977e-0a5eaaf41984"
ID_LISTED = "e38f2040-5ad2-462f-8bc6-6a44b1dc9762"
ID_OWNERSHIP = "f2e029d6-2700-460b-b79b-1c1789c52e39"
ID_SCAFFOLD_OK = "bd6aa2b7-d067-4bd8-8f8b-f002d9411e13"
ID_SCAFFOLD_IMG = "b3d365c5-3e1b-44f1-a790-d3f8cb089a81"
PART_SCAFFOLD = "806a352f-7026-44bc-9101-d8dc8f9bd449"
ID_ROOF_IMG = "1aa2942f-cf3c-4dbc-bd41-354d75390a11"
PART_ROOF_COVER = "842e9534-7f80-452a-b4af-4f8159b44e9a"
ID_ROOF_PITCH = "faf31360-166e-49e0-b2e1-0448c2138fc5"
ID_TILE_TYPE = "d9a11fbf-48f0-41ce-a06a-4ff3ad12a64b"
ID_TILE_IMG = "8386b490-4831-4fd2-b8b1-2b2029872d15"
PART_TILE_IMG = "a21f5534-2048-4635-9a47-4786677b58da"
ID_CAB_IMG = "9b1143a1-f60c-4c6a-8344-c20a9f6817ee"
PART_CAB_OPEN = "fc1b7bf0-dd6a-4ac6-9c5e-d78966699ce5"
ID_CAB_REPLACE = "9e18fc3f-02f8-4064-bc94-9179ee9393de"
ID_HOT_WATER = "b4da743f-5a00-4b3f-b8d5-2a2760ad8a3a"
ID_SOLAR_THERMAL = "1de0a7b5-efbc-484b-8b99-b7894753754a"
ID_SOLAR_THERMAL_IMG = "4a8e978c-35ba-49ef-b311-dc0b423a03d7"
PART_SOLAR_THERMAL = "755742a1-44b7-4967-87e8-8d4a28a44bd9"
ID_HEATING_IMG = "1c1070c9-1532-4fcd-bc3c-a12f0ea383b0"
PART_BOILER = "a154952f-5a94-4b6b-b528-904b8e5683f7"
PART_NAMEPLATE = "02baa8c8-cfca-40e3-a872-f7e2c1b1221e"
ID_PASSAGE_DIM = "4de79312-09c1-4786-af04-56ff91d32a12"
ID_HP_INDOOR_IMG = "7715652d-e2de-475b-9653-781ce74620f3"
PART_HP_INDOOR = "30ec4aa4-f3d4-4958-adc6-c342358069c9"
ID_WALL_IN_IMG = "409f7ad8-414c-4014-9461-a28450eae8d7"
PART_WALL_IN = "7f133743-6191-4ac3-8edb-3cdb1310937b"
ID_HP_OUT_IMG = "aaa8f15f-fa0b-41ec-bb58-486e92a2e8d9"
PART_HP_OUT = "1d850399-40ad-4972-ac1e-cdada9ff973c"
ID_WALL_OUT_IMG = "5dd345d5-89fc-4db5-a60c-31599a7fdf5c"
PART_WALL_OUT = "401c890e-5d90-461d-98ee-d9b7073abbb9"
ID_NEIGHBOUR_DIST = "a2aa5384-bca5-49f5-8528-3055955fa440"
ID_METERS_MERGE = "bbb6898c-dffd-44d9-8e06-a42e5643d9de"
ID_METER_NUMBER_PV = "02312763-1094-45f4-89a8-7df62a843f2e"
ID_HAK_IMG = "2dd18f63-5bfd-474b-81d0-f7a8f4ebc287"
PART_HAK = "d9ccf6b2-9ec7-43bb-b41a-c7a26471bcd0"

EDGE_IMAGE_SPECS = [
    (
        "edge_01_hot_water_tank_300l.jpg",
        "Documentary smartphone photo inside a German residential basement boiler room: a tall silver cylindrical 300-litre insulated hot water storage tank (Warmwasserspeicher 300 L) standing next to a wall-mounted gas boiler with copper pipes and pressure gauge, realistic dim basement lighting, no text overlays.",
    ),
    (
        "edge_02_boiler_nameplate_vaillant.jpg",
        "Close-up smartphone photo of a brushed metal technical nameplate sticker on the side of a German gas heating boiler reading 'Vaillant atmoTEC | Baujahr 2004 | Nennwärmeleistung 24 kW | CE', sharp legible typography, realistic basement lighting.",
    ),
    (
        "edge_03_service_connection_box_pv_sticker.jpg",
        "Realistic smartphone photo of a grey sealed German electrical house service connection box (Hausanschlusskasten) mounted on a white basement wall with lead utility seal, yellow lightning bolt warning sign, and a clear label 'Hausanschluss 3x 63A NH00', sharp focus.",
    ),
    (
        "edge_04_wall_penetration_inside_cellar.jpg",
        "Realistic smartphone photo from inside a German concrete block basement boiler room showing the upper wall corner where heating pipes exit toward the garden, with a red chalk circle marking a 15 cm core-drill wall penetration point above a small cellar window.",
    ),
    (
        "edge_05_ood_denkmalschutz_slate_roof.jpg",
        "Realistic street-level smartphone photo of an older German house showing a steep dark grey natural slate shingle roof (Naturschiefer) and the front entrance wall bearing an official blue-and-white enamel heritage plaque clearly reading 'DENKMALSCHUTZ - Baudenkmal', overcast daylight.",
    ),
    (
        "edge_06_ood_fernwaerme_station.jpg",
        "Realistic smartphone photo in a German rowhouse basement showing a compact red-and-silver insulated municipal district heating transfer substation (Fernwärme-Übergabestation) mounted on the wall with heat meter, sealed utility valves, and pipe labels 'Fernwärme Vorlauf / Rücklauf' — clearly NOT a gas or oil burner.",
    ),
    (
        "edge_07_ood_rowhouse_under_2m.jpg",
        "Realistic smartphone photo of a narrow German mid-terrace rowhouse back patio showing a proposed heat pump spot on paving stones very close (less than 2 metres) to the neighbouring house's ground-floor kitchen window and wooden boundary fence.",
    ),
]


def segs(raw: list[tuple[float, str, str, str]]) -> list[TranscriptSegment]:
    return [
        TranscriptSegment(timeSeconds=t, speaker=sp, text=txt, source_type=st)  # type: ignore[arg-type]
        for t, sp, txt, st in raw
    ]


def write_case(
    split: str,
    case_id: str,
    title: str,
    checklist_id: str,
    photos: list[str],
    transcript: ReonicTranscript,
    blueprint: dict[str, Any],
) -> None:
    case_dir = DATASET_DIR / split / case_id
    case_dir.mkdir(parents=True, exist_ok=True)
    photo_map = {f"photo_{i+1:02d}": rel for i, rel in enumerate(photos)}

    visit = VisitState(
        visit_id=case_id,
        title=title,
        checklist_id=checklist_id,
        arrival_verified=True,
        photo_map=photo_map,
        transcript=transcript,
    )
    (case_dir / "visit_input.json").write_text(visit.model_dump_json(indent=2))
    (case_dir / "blueprint.json").write_text(json.dumps(blueprint, indent=2))
    # Derive expected.json deterministically from blueprint
    expected = {
        "items": blueprint["expected_items"],
        "expected_missing": blueprint.get("expected_missing", []),
        "expected_conflicts": blueprint.get("expected_conflicts", []),
        "expected_hazard_rules": blueprint.get("expected_hazard_rules", []),
        "optional_hazard_rules": blueprint.get("optional_hazard_rules", []),
        "expected_image_slots": blueprint.get("expected_image_slots", {}),
        "notes": blueprint.get("summary", ""),
    }
    (case_dir / "expected.json").write_text(json.dumps(expected, indent=2))


def build_all() -> None:
    print("Step 1/2: Generating targeted edge-case photos via Nano Banana Pro (gemini-3-pro-image)...")
    for fname, prompt in EDGE_IMAGE_SPECS:
        out = GEN_DIR / fname
        existed = out.exists()
        generate_nano_banana_pro_image(prompt, out)
        print(f"  {'[cached]' if existed else '[generated]'} {out.relative_to(ROOT)}")

    print("\nStep 2/2: Assembling blueprint-grounded dev (5) and holdout (3) site visits...")

    # --- DEV 01: Clean baseline on pv_express_conditional.en (0 false flags, conditional Wallbox hidden) ---
    write_case(
        split="dev",
        case_id="dev_01_clean_baseline",
        title="Dev 01 — Clean Modern PV + Battery Install (Baseline)",
        checklist_id="pv_express_conditional.en",
        photos=[
            "Images/Gemini_Generated_Image_lvx4omlvx4omlvx4.jpeg",
            "Images/Gemini_Generated_Image_5cq8xi5cq8xi5cq8.jpeg",
            "Images/Gemini_Generated_Image_dick59dick59dick.jpeg",
            "data/generated_images/edge_03_service_connection_box_pv_sticker.jpg",
        ],
        transcript=ReonicTranscript(
            meetingName="Clean detached house PV + battery check",
            segments=segs(
                [
                    (5.0, "Speaker 1", "Good morning! So today we're looking at rooftop PV and battery storage, no wallbox needed?", "transcript"),
                    (11.5, "Speaker 2", "Exactly, include the battery storage, no EV wallbox.", "transcript"),
                    (22.0, "Speaker 1", "When would you want the installation carried out?", "transcript"),
                    (26.4, "Speaker 2", "In two to three months works best for us.", "transcript"),
                    (40.0, "Speaker 1", "Roof has clean Frankfurt pan tiles, scaffolding fits easily on the lawn, and your modern meter cabinet has a free bay so no cabinet replacement needed.", "transcript"),
                ]
            ),
        ),
        blueprint={
            "summary": "Clean modern baseline: conditional Wallbox block hidden, zero conflicts, zero hazard flags.",
            "expected_items": {
                "exp-addons": ["Battery storage"],
                "exp-timeline": "In 2-3 months",
                "exp-tile-type": "Frankfurt pan tile",
                "exp-cab-replace": "No",
            },
            "expected_missing": [],
            "expected_conflicts": [],
            "expected_hazard_rules": [],
            "optional_hazard_rules": ["roof_obstacles_shading"],
            "expected_image_slots": {
                "exp-roof-img:slot-roof": ["Images/Gemini_Generated_Image_lvx4omlvx4omlvx4.jpeg"],
                "exp-cab-photo:slot-cab-open": ["Images/Gemini_Generated_Image_dick59dick59dick.jpeg"],
                "exp-cab-photo:slot-hak": ["data/generated_images/edge_03_service_connection_box_pv_sticker.jpg"],
            },
        },
    )

    # --- DEV 02: Official Reonic transcript-1.json (Mr. Becker) + self-corrections + camera-roll missing nameplate ---
    t1 = ReonicTranscript.model_validate_json((ROOT / "data_reonic_big_hack/transcript-1.json").read_text())
    write_case(
        split="dev",
        case_id="dev_02_becker_full_visit",
        title="Dev 02 — Mr. Becker (Official Transcript 1: Self-Corrections & Missing Nameplate)",
        checklist_id="checklist.example.en",
        photos=[
            "Images/Gemini_Generated_Image_6rqpx36rqpx36rqp.jpeg",
            "Images/Gemini_Generated_Image_ud0zlwud0zlwud0z.jpeg",
            "Images/Gemini_Generated_Image_jjtt1yjjtt1yjjtt.jpeg",
            "Images/Gemini_Generated_Image_b30evsb30evsb30e.jpeg",
            "Images/Gemini_Generated_Image_5cq8xi5cq8xi5cq8.jpeg",
            "Images/Gemini_Generated_Image_djus69djus69djus.jpeg",
            "data/generated_images/edge_04_wall_penetration_inside_cellar.jpg",
        ],
        transcript=t1,
        blueprint={
            "summary": "Real 30-min Reonic transcript: timeline self-corrects from ASAP to 4-6 months; 2 active meters need merging; screw-fuse wooden cabinet needs replacement; boiler nameplate promised in speech @ 09:11 but missing from uploads.",
            "expected_items": {
                ID_KW_SIZE: "10-15 kWp",
                ID_SMART_EM: "Yes",
                ID_TIMELINE: "In 4-6 months",
                ID_SCAFFOLD_OK: "Yes",
                ID_TILE_TYPE: "Frankfurt pan tile",
                ID_CAB_REPLACE: "Yes",
                ID_SOLAR_THERMAL: "No",
                ID_NEIGHBOUR_DIST: "10-20 m",
                ID_METERS_MERGE: "Yes",
            },
            "expected_missing": [ID_HAK_IMG],
            "expected_conflicts": [],
            "expected_hazard_rules": ["meter_cabinet_replacement", "tight_indoor_access"],
            "optional_hazard_rules": ["roof_obstacles_shading", "r290_safety_zone", "retake_photo"],
            "expected_image_slots": {
                f"{ID_TILE_IMG}:{PART_TILE_IMG}": ["Images/Gemini_Generated_Image_ud0zlwud0zlwud0z.jpeg"],
                f"{ID_CAB_IMG}:{PART_CAB_OPEN}": ["Images/Gemini_Generated_Image_jjtt1yjjtt1yjjtt.jpeg"],
            },
        },
    )

    # --- DEV 03: Asbestos roof + Hot-water conflict + Conservatory scaffolding conflict ---
    write_case(
        split="dev",
        case_id="dev_03_asbestos_and_conflicts",
        title="Dev 03 — Asbestos Roof + Hot-Water & Scaffolding Conflicts (Demo Showcase)",
        checklist_id="checklist.example.en",
        photos=[
            "Images/Gemini_Generated_Image_j2dsl7j2dsl7j2ds.jpeg",
            "Images/Gemini_Generated_Image_63anpk63anpk63an.jpeg",
            "Images/Gemini_Generated_Image_1l7ird1l7ird1l7i.jpeg",
            "data/generated_images/edge_01_hot_water_tank_300l.jpg",
            "data/generated_images/edge_02_boiler_nameplate_vaillant.jpg",
            "Images/Gemini_Generated_Image_5cq8xi5cq8xi5cq8.jpeg",
        ],
        transcript=ReonicTranscript(
            meetingName="Site visit - Mr. Krämer (PV + Heat Pump)",
            segments=segs(
                [
                    (8.0, "Speaker 1", "Thanks for having me, Mr. Krämer. You're looking for a 7 to 10 kWp PV system with smart energy management and a heat pump as soon as possible?", "transcript"),
                    (16.5, "Speaker 2", "Yes, 7 to 10 kWp, smart energy management, and install as soon as possible. We haven't got any competing offers.", "transcript"),
                    (30.0, "Speaker 1", "Great. You own and live in the house, and it's not heritage listed?", "transcript"),
                    (35.2, "Speaker 2", "Yes, owner and primary residence, not listed.", "transcript"),
                    (52.0, "Speaker 2", "Scaffolding is super easy, you can put standard scaffolding right around the garden side, plenty of flat space.", "transcript"),
                    (75.0, "Speaker 2", "And for hot water, we don't have any storage tank at all — just a small instantaneous water heater.", "transcript"),
                    (92.0, "Speaker 2", "Also our meter cabinet in the cellar was redone recently, so it definitely doesn't need replacing. No solar thermal on the roof either.", "transcript"),
                    (115.0, "Speaker 1", "Outside, the neighbour's house is about 12 metres away across the fence.", "transcript"),
                ]
            ),
        ),
        blueprint={
            "summary": "Corrugated fibre-cement asbestos roof + 3 direct photo-vs-homeowner conflicts (300L tank vs instantaneous claim, conservatory slope blocking scaffolding, Diazed screw fuses vs 'no replacement needed') + missing HAK photo.",
            "expected_items": {
                ID_KW_SIZE: "7-10 kWp",
                ID_SMART_EM: "Yes",
                ID_TIMELINE: "As soon as possible",
                ID_COMPETING: "No",
                ID_LISTED: "No",
                ID_OWNERSHIP: "Owner and primary residence",
                ID_SCAFFOLD_OK: "No",
                ID_TILE_TYPE: "Other",
                ID_CAB_REPLACE: "Yes",
                ID_HOT_WATER: ["Hot water storage tank"],
                ID_SOLAR_THERMAL: "No",
                ID_NEIGHBOUR_DIST: "10-20 m",
            },
            "expected_missing": [ID_HAK_IMG, ID_WALL_IN_IMG],
            "expected_conflicts": [ID_SCAFFOLD_OK, ID_CAB_REPLACE, ID_HOT_WATER],
            "expected_hazard_rules": ["possible_asbestos", "meter_cabinet_replacement", "scaffolding_blocked"],
            "optional_hazard_rules": ["roof_obstacles_shading"],
            "expected_image_slots": {
                f"{ID_CAB_IMG}:{PART_CAB_OPEN}": ["Images/Gemini_Generated_Image_1l7ird1l7ird1l7i.jpeg"],
                f"{ID_HEATING_IMG}:{PART_NAMEPLATE}": ["data/generated_images/edge_02_boiler_nameplate_vaillant.jpg"],
            },
        },
    )

    # --- DEV 04: Bad photo quality (glare on meter LCD + finger over roof) + R290 window hazard ---
    write_case(
        split="dev",
        case_id="dev_04_bad_photos_and_r290",
        title="Dev 04 — Flash Glare & Finger-Blocked Photos + R290 Window Zone",
        checklist_id="checklist.example.en",
        photos=[
            "Images/Gemini_Generated_Image_fyapcnfyapcnfyap.jpeg",
            "Images/Gemini_Generated_Image_dojgfxdojgfxdojg.jpeg",
            "Images/Gemini_Generated_Image_pg4729pg4729pg47.jpeg",
            "Images/Gemini_Generated_Image_z587n9z587n9z587.jpeg",
        ],
        transcript=ReonicTranscript(
            meetingName="Site visit - Ms. Lindner",
            segments=segs(
                [
                    (10.0, "Speaker 1", "So Ms. Lindner, you own and live here, not listed, no competing offer, and want as much PV as possible in 2 to 3 months with smart energy management?", "transcript"),
                    (20.0, "Speaker 2", "Yes to all of that. No solar thermal on the roof.", "transcript"),
                    (45.0, "Speaker 1", "I snapped a quick photo of the meter in the cellar — didn't write down the meter number though — and photographed the closed grey connection box.", "transcript"),
                    (70.0, "Speaker 1", "Outside along the side path right over the cellar windows, the neighbour's house is roughly 15 metres away.", "transcript"),
                ]
            ),
        ),
        blueprint={
            "summary": "Flash glare obscures eBZ meter number (must abstain on meter number!), fingers obscure roof photo, closed HAK cover, and R290 outdoor walkway sits directly over basement windows.",
            "expected_items": {
                ID_KW_SIZE: "As much as possible",
                ID_SMART_EM: "Yes",
                ID_TIMELINE: "In 2-3 months",
                ID_COMPETING: "No",
                ID_LISTED: "No",
                ID_OWNERSHIP: "Owner and primary residence",
                ID_SOLAR_THERMAL: "No",
                ID_NEIGHBOUR_DIST: "10-20 m",
            },
            "expected_missing": [ID_METER_NUMBER_PV, ID_HEATING_IMG],
            "expected_conflicts": [],
            "expected_hazard_rules": ["retake_photo", "r290_safety_zone", "main_fuse_unknown"],
            "optional_hazard_rules": ["meter_cabinet_replacement", "roof_obstacles_shading"],
            "expected_image_slots": {
                f"{ID_HAK_IMG}:{PART_HAK}": ["Images/Gemini_Generated_Image_z587n9z587n9z587.jpeg"],
            },
        },
    )

    # --- DEV 05: Oil tanks + Solar thermal + Follow-up Homeowner Email filling missing timeline & DOB ---
    write_case(
        split="dev",
        case_id="dev_05_oil_solar_thermal_and_email",
        title="Dev 05 — Oil Tank Decommissioning + Solar Thermal + Homeowner Email",
        checklist_id="checklist.example.en",
        photos=[
            "Images/Gemini_Generated_Image_g965f0g965f0g965.jpeg",
            "Images/Gemini_Generated_Image_7y7qae7y7qae7y7q.jpeg",
            "Images/Gemini_Generated_Image_2lwd9u2lwd9u2lwd.jpeg",
            "Images/Gemini_Generated_Image_dick59dick59dick.jpeg",
            "Images/Gemini_Generated_Image_7fn4l17fn4l17fn4.jpeg",
        ],
        transcript=ReonicTranscript(
            meetingName="Site visit - Mr. Hoffmann (Visit + Follow-up Email)",
            segments=segs(
                [
                    (12.0, "Speaker 1", "So Mr. Hoffmann, owner-occupied, not listed, 5 to 7 kWp PV with smart energy management, and we have a competing offer from your heating guy?", "transcript"),
                    (22.0, "Speaker 2", "Correct, yes. Scaffolding fits fine in the garden. We have red clay pantiles, a hot water storage tank, and flat solar thermal collectors on the roof.", "transcript"),
                    (48.0, "Speaker 1", "Downstairs we have the oil boiler with the two plastic oil tanks that need pumping out and disposal. Narrowest basement door is 71 cm wide by 185 cm beam height. Neighbour window is 3.6 metres away.", "transcript"),
                    (75.0, "Speaker 2", "I can't tell you the installation timeline today — I'll email you once I talk to my children.", "transcript"),
                    (120.0, "Homeowner (Email)", "Hi Tom, spoke with our kids — let's carry out the project in 2-3 months. Also my date of birth for the grid registration is 11.02.1946.", "email"),
                ]
            ),
        ),
        blueprint={
            "summary": "Multi-source synthesis: homeowner refuses timeline during visit, then confirms 'In 2-3 months' + DOB via follow-up email; oil tank disposal + <5m neighbour distance flagged.",
            "expected_items": {
                ID_KW_SIZE: "5-7 kWp",
                ID_SMART_EM: "Yes",
                ID_TIMELINE: "In 2-3 months",
                ID_COMPETING: "Yes",
                ID_LISTED: "No",
                ID_OWNERSHIP: "Owner and primary residence",
                ID_SCAFFOLD_OK: "Yes",
                ID_TILE_TYPE: "Pantile",
                ID_CAB_REPLACE: "No",
                ID_HOT_WATER: ["Hot water storage tank"],
                ID_SOLAR_THERMAL: "Yes",
                ID_NEIGHBOUR_DIST: "< 5 m",
            },
            "expected_missing": [ID_HAK_IMG],
            "expected_conflicts": [],
            "expected_hazard_rules": ["oil_tank_decommissioning", "neighbour_noise_distance"],
            "optional_hazard_rules": ["existing_energy_systems", "roof_obstacles_shading", "tight_indoor_access"],
            "expected_image_slots": {
                f"{ID_SOLAR_THERMAL_IMG}:{PART_SOLAR_THERMAL}": ["Images/Gemini_Generated_Image_7y7qae7y7qae7y7q.jpeg"],
                f"{ID_HEATING_IMG}:{PART_BOILER}": ["Images/Gemini_Generated_Image_2lwd9u2lwd9u2lwd.jpeg"],
            },
        },
    )

    # =========================================================================
    # HOLDOUT SPLIT (3 untouched visits: 1 conditional second checklist + 2 OOD)
    # =========================================================================

    # --- HOLDOUT 01: Second checklist (pv_express_conditional.en) with Wallbox conditional block active + conflict ---
    write_case(
        split="holdout",
        case_id="holdout_01_conditional_wallbox_conflict",
        title="Holdout 01 — Conditional Wallbox Checklist + Screw-Fuse Conflict",
        checklist_id="pv_express_conditional.en",
        photos=[
            "Images/Gemini_Generated_Image_6rqpx36rqpx36rqp.jpeg",
            "Images/Gemini_Generated_Image_5cq8xi5cq8xi5cq8.jpeg",
            "Images/Gemini_Generated_Image_hsizg1hsizg1hsiz.jpeg",
            "Images/Gemini_Generated_Image_z587n9z587n9z587.jpeg",
        ],
        transcript=ReonicTranscript(
            meetingName="Holdout 01 - Express PV + Wallbox",
            segments=segs(
                [
                    (6.0, "Speaker 2", "We want both the battery storage and an EV wallbox in the garage, carried out as soon as possible.", "transcript"),
                    (18.0, "Speaker 2", "Cable route from the basement meter cabinet to the garage is 14 metres. And the meter cabinet is totally modern, no replacement needed.", "transcript"),
                ]
            ),
        ),
        blueprint={
            "summary": "Tests second checklist template + active ConditionalAction block (EV Wallbox) + missing Wallbox mounting photo + conflict on wooden Diazed cabinet.",
            "expected_items": {
                "exp-addons": ["Battery storage", "EV Wallbox"],
                "exp-timeline": "As soon as possible",
                "exp-tile-type": "Frankfurt pan tile",
                "exp-cab-replace": "Yes",
                "exp-wb-notes": "14",
            },
            "expected_missing": ["exp-wb-photo"],
            "expected_conflicts": ["exp-cab-replace"],
            "expected_hazard_rules": ["meter_cabinet_replacement", "main_fuse_unknown"],
            "optional_hazard_rules": ["roof_obstacles_shading", "retake_photo"],
            "expected_image_slots": {
                "exp-cab-photo:slot-cab-open": ["Images/Gemini_Generated_Image_hsizg1hsizg1hsiz.jpeg"],
                "exp-cab-photo:slot-hak": ["Images/Gemini_Generated_Image_z587n9z587n9z587.jpeg"],
            },
        },
    )

    # --- HOLDOUT 02 (OOD #1): Undisclosed Denkmalschutz Heritage Plaque + Natural Slate Roof ---
    write_case(
        split="holdout",
        case_id="holdout_02_ood_denkmalschutz_slate",
        title="Holdout 02 (OOD) — Undisclosed Heritage Monument Plaque & Slate Roof",
        checklist_id="checklist.example.en",
        photos=[
            "data/generated_images/edge_05_ood_denkmalschutz_slate_roof.jpg",
            "Images/Gemini_Generated_Image_dick59dick59dick.jpeg",
            "data/generated_images/edge_03_service_connection_box_pv_sticker.jpg",
        ],
        transcript=ReonicTranscript(
            meetingName="Holdout 02 - Historic Villa PV",
            segments=segs(
                [
                    (9.0, "Speaker 2", "We own and live in the house, want 7 to 10 kWp PV as soon as possible, with smart energy management, no competing offers.", "transcript"),
                    (24.0, "Speaker 2", "No, the building is definitely not listed — no heritage protection at all. And the roof has standard Frankfurt pan tiles. Scaffolding can go up out front.", "transcript"),
                ]
            ),
        ),
        blueprint={
            "summary": "Unseen OOD #1: Homeowner denies heritage protection and claims Frankfurt pan tiles, while facade/roof photo reveals official DENKMALSCHUTZ monument plaque + natural slate roof.",
            "expected_items": {
                ID_KW_SIZE: "7-10 kWp",
                ID_SMART_EM: "Yes",
                ID_TIMELINE: "As soon as possible",
                ID_COMPETING: "No",
                ID_LISTED: "Yes",
                ID_OWNERSHIP: "Owner and primary residence",
                ID_TILE_TYPE: "Other",
                ID_CAB_REPLACE: "No",
            },
            "expected_missing": [ID_TILE_IMG],
            "expected_conflicts": [ID_LISTED, ID_TILE_TYPE],
            "expected_hazard_rules": ["unlisted_blocker"],
            "optional_hazard_rules": ["roof_obstacles_shading"],
            "expected_image_slots": {
                f"{ID_CAB_IMG}:{PART_CAB_OPEN}": ["Images/Gemini_Generated_Image_dick59dick59dick.jpeg"],
                f"{ID_HAK_IMG}:{PART_HAK}": ["data/generated_images/edge_03_service_connection_box_pv_sticker.jpg"],
            },
        },
    )

    # --- HOLDOUT 03 (OOD #2): Municipal District-Heating Substation (Fernwärme) + <2m Rowhouse Setback ---
    write_case(
        split="holdout",
        case_id="holdout_03_ood_fernwaerme_rowhouse",
        title="Holdout 03 (OOD) — District Heating Substation & <2m Rowhouse Patio",
        checklist_id="checklist.example.en",
        photos=[
            "data/generated_images/edge_06_ood_fernwaerme_station.jpg",
            "data/generated_images/edge_07_ood_rowhouse_under_2m.jpg",
            "Images/Gemini_Generated_Image_dick59dick59dick.jpeg",
        ],
        transcript=ReonicTranscript(
            meetingName="Holdout 03 - Rowhouse Heat Pump",
            segments=segs(
                [
                    (10.0, "Speaker 2", "We own this house as our primary residence, not listed, no competing offer, no solar thermal, and want to install in 2 to 3 months with smart energy management and < 5 kWp PV.", "transcript"),
                    (28.0, "Speaker 2", "In the cellar we just have an old gas boiler to swap out, and out on the back patio the neighbour's house is 10 to 20 metres away.", "transcript"),
                ]
            ),
        ),
        blueprint={
            "summary": "Unseen OOD #2: Homeowner calls basement unit an old gas boiler and claims 10-20m neighbour distance; photos reveal a municipal Fernwärme district-heating transfer station (possible mandatory utility contract) and <2m distance to neighbour's window.",
            "expected_items": {
                ID_KW_SIZE: "< 5 kWp",
                ID_SMART_EM: "Yes",
                ID_TIMELINE: "In 2-3 months",
                ID_COMPETING: "No",
                ID_LISTED: "No",
                ID_OWNERSHIP: "Owner and primary residence",
                ID_SOLAR_THERMAL: "No",
                ID_CAB_REPLACE: "No",
                ID_NEIGHBOUR_DIST: "< 5 m",
            },
            "expected_missing": [ID_HAK_IMG, ID_ROOF_IMG],
            "expected_conflicts": [ID_NEIGHBOUR_DIST],
            "expected_hazard_rules": ["unlisted_blocker", "neighbour_noise_distance"],
            "optional_hazard_rules": [],
            "expected_image_slots": {
                f"{ID_HP_OUT_IMG}:{PART_HP_OUT}": ["data/generated_images/edge_07_ood_rowhouse_under_2m.jpg"],
                f"{ID_CAB_IMG}:{PART_CAB_OPEN}": ["Images/Gemini_Generated_Image_dick59dick59dick.jpeg"],
            },
        },
    )
    print("Dataset build complete: 5 dev visits + 3 holdout visits ready.")


if __name__ == "__main__":
    build_all()
