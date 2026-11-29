from __future__ import annotations
from typing import Any, Literal
from pydantic import BaseModel, Field


# --- Official Reonic Checklist Schema (mirrors checklist.types.ts verbatim) ---

ChecklistItemType = Literal[
    "Checkbox",
    "Radio",
    "Image",
    "Freetext",
    "Signature",
    "Title",
    "Description",
    "PlannedLayout",
    "Datasheets",
    "ComponentList",
    "CircuitPlan",
]

FILLABLE_TYPES = {"Checkbox", "Radio", "Image", "Freetext"}
DISPLAY_ONLY_TYPES = {
    "Title",
    "Description",
    "PlannedLayout",
    "Datasheets",
    "ComponentList",
    "CircuitPlan",
}


class PartFilledCondition(BaseModel):
    type: Literal["partFilled"] = "partFilled"
    filled: bool
    itemId: str
    partId: str


class ConditionalAction(BaseModel):
    action: Literal["show", "hide"]
    condition: PartFilledCondition


class CheckboxPart(BaseModel):
    id: str
    text: str
    required: bool = False


class RadioPart(BaseModel):
    id: str
    text: str


class ImagePart(BaseModel):
    id: str
    title: str
    description: str = ""
    required: bool = False
    maxAttachments: int = 10
    allowedAttachmentType: str = "Image"


class ChecklistItem(BaseModel):
    """Unified Pydantic representation of all 11 Reonic ChecklistItem variants in checklist.types.ts."""

    id: str
    type: ChecklistItemType
    title: str = ""
    description: str = ""
    conditionalAction: ConditionalAction | None = None
    # Radio / Freetext / Signature
    required: bool = False
    isDropdown: bool = False
    rows: int = 3
    isSingleLine: bool = False
    locksSegment: bool = False
    signingPersonType: Literal["User", "Customer", "Other"] | None = None
    # Parts (CheckboxPart | RadioPart | ImagePart)
    parts: list[ dict ] = Field(default_factory=list)
    # Installation-stage display items
    itemsToShow: list[str] = Field(default_factory=list)
    datasheetItemsToShow: list[str] = Field(default_factory=list)
    warrantyItemsToShow: list[str] = Field(default_factory=list)
    instructionItemsToShow: list[str] = Field(default_factory=list)

    def checkbox_parts(self) -> list[CheckboxPart]:
        return [CheckboxPart.model_validate(p) for p in self.parts]

    def radio_parts(self) -> list[RadioPart]:
        return [RadioPart.model_validate(p) for p in self.parts]

    def image_parts(self) -> list[ImagePart]:
        return [ImagePart.model_validate(p) for p in self.parts]


class ChecklistSegment(BaseModel):
    name: str
    textColor: str = "#ffffff"
    backgroundColor: str = "#425889"
    conditionalAction: ConditionalAction | None = None
    items: list[ChecklistItem]


class ChecklistBlock(BaseModel):
    name: str
    textColor: str = "#ffffff"
    backgroundColor: str = "#425889"
    conditionalAction: ConditionalAction | None = None
    segments: list[ChecklistSegment]


class ReonicChecklist(BaseModel):
    name: str | None = None
    type: str = "h360Offer"
    blocks: list[ChecklistBlock]


# --- Official Reonic Transcript Schema (mirrors transcript-1..3.json verbatim) ---

class TranscriptSegment(BaseModel):
    timeSeconds: float
    speaker: str
    text: str
    source_type: Literal["transcript", "voice_note", "email"] = "transcript"


class ReonicTranscript(BaseModel):
    meetingName: str = "Site visit"
    segments: list[TranscriptSegment] = Field(default_factory=list)


# --- Copilot Pipeline Extraction & Output Models ---

ItemStatus = Literal["filled", "missing", "conflict", "needs_human"]
FlagLevel = Literal["high", "medium", "low"]
SourceType = Literal["photo", "transcript", "voice_note", "email", "human"]

HAZARD_CUE_VOCAB = (
    "asbestos_corrugated_cement",
    "screw_fuses",
    "wooden_meter_board",
    "no_free_meter_space",
    "closed_connection_box",
    "unreadable_meter_or_nameplate",
    "narrow_passage_or_low_ceiling",
    "neighbour_under_5m",
    "r290_shaft_or_window_within_1m",
    "scaffolding_blocked",
    "oil_tank_disposal_needed",
    "roof_obstacles_or_shading",
    "existing_pv_or_balcony_solar",
    "existing_solar_thermal",
)


class PhotoQuality(BaseModel):
    blurry: bool = False
    too_dark: bool = False
    reflection: bool = False
    obstructed: bool = False  # fingers, shadows, objects blocking view
    usable: bool = True


class ImageSlotMatch(BaseModel):
    item_id: str
    part_id: str
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)


class ItemVisualObservation(BaseModel):
    item_id: str
    value: str
    part_id: str | None = None
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)
    region_note: str | None = None


class PhotoObservation(BaseModel):
    photo_id: str
    category: str = "other"
    slot_matches: list[ImageSlotMatch] = Field(default_factory=list)
    observations: list[ItemVisualObservation] = Field(default_factory=list)
    hazard_cues: list[str] = Field(default_factory=list)
    unlisted_hazard: str | None = None
    quality: PhotoQuality = Field(default_factory=PhotoQuality)
    summary: str = ""


class Claim(BaseModel):
    item_id: str
    value: str
    part_id: str | None = None
    segment_index: int
    time_seconds: float = 0.0
    quote: str
    speaker: str
    source_type: Literal["transcript", "voice_note", "email"] = "transcript"
    hedged: bool = False


class SpokenPhotoPromise(BaseModel):
    """Tracks when a consultant says out loud they are photographing a specific ImagePart."""

    item_id: str
    part_id: str
    segment_index: int
    time_seconds: float = 0.0
    quote: str


class Stage2Extraction(BaseModel):
    claims: list[Claim] = Field(default_factory=list)
    photo_promises: list[SpokenPhotoPromise] = Field(default_factory=list)
    transcript_hazards: list[str] = Field(default_factory=list)
    unlisted_transcript_hazard: str | None = None


class EvidenceRef(BaseModel):
    type: SourceType
    photo_id: str | None = None
    file: str | None = None
    segment_index: int | None = None
    time_seconds: float | None = None
    speaker: str | None = None
    quote: str | None = None
    note: str | None = None


class FilledImagePart(BaseModel):
    part_id: str
    title: str
    required: bool = False
    photo_ids: list[str] = Field(default_factory=list)
    files: list[str] = Field(default_factory=list)
    status: ItemStatus = "missing"
    promised_in_transcript: bool = False
    note: str | None = None
    evidence: list[EvidenceRef] = Field(default_factory=list)


class FilledItem(BaseModel):
    item_id: str
    item_type: ChecklistItemType
    title: str = ""
    value: str | list[str] | None = None
    selected_part_ids: list[str] = Field(default_factory=list)
    image_parts: dict[str, FilledImagePart] = Field(default_factory=dict)
    status: ItemStatus = "missing"
    confidence: float = 0.0
    evidence: list[EvidenceRef] = Field(default_factory=list)
    note: str | None = None
    photo_candidate: str | list[str] | None = None
    transcript_candidate: str | list[str] | None = None


class Flag(BaseModel):
    level: FlagLevel
    rule_id: str
    text: str
    evidence: list[EvidenceRef] = Field(default_factory=list)
    citation_title: str | None = None
    citation_url: str | None = None
    acknowledged: bool = False


class ExportGate(BaseModel):
    ready: bool
    blocking_items: list[str] = Field(default_factory=list)
    pending_signatures: list[str] = Field(default_factory=list)


class ApiTraceEntry(BaseModel):
    partner: str  # "Gemini Vision" | "Gemini Reasoning" | "Gradium STT" | "Tavily Search" | "Vonage SMS" | "ClickStack OTLP"
    action: str
    detail: str = ""
    mapped_to: list[str] = Field(default_factory=list)
    status: Literal["ok", "warning"] = "ok"


class VisitState(BaseModel):
    visit_id: str
    title: str = "Site Visit"
    checklist_id: str = "checklist.example.en"
    homeowner_phone: str = "4915162495729"
    arrival_verified: bool = False
    otp_code: str | None = None
    photo_map: dict[str, str] = Field(default_factory=dict)  # photo_01 -> relative path
    transcript: ReonicTranscript = Field(default_factory=ReonicTranscript)
    photo_observations: dict[str, PhotoObservation] = Field(default_factory=dict)
    stage2: Stage2Extraction = Field(default_factory=Stage2Extraction)
    human_overrides: dict[str, FilledItem] = Field(default_factory=dict)
    flag_overrides: dict[str, dict[str, Any]] = Field(default_factory=dict)
    items: dict[str, FilledItem] = Field(default_factory=dict)
    visible_item_ids: list[str] = Field(default_factory=list)
    flags: list[Flag] = Field(default_factory=list)
    api_trace: list[ApiTraceEntry] = Field(default_factory=list)
    export_gate: ExportGate = Field(default_factory=lambda: ExportGate(ready=False))
