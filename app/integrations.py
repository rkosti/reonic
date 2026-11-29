from __future__ import annotations

import asyncio
import base64
import hashlib
import io
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from PIL import Image

from app.schemas import (
    HAZARD_CUE_VOCAB,
    PhotoObservation,
    ReonicChecklist,
    ReonicTranscript,
    Stage2Extraction,
    VisitState,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

CACHE_DIR = ROOT / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
DIAGRAMS_DIR = ROOT / "data" / "diagrams"
DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("gemini") or ""
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
GEMINI_IMAGE_MODEL = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3-pro-image")
GRADIUM_API_KEY = os.getenv("GRADIUM_API_KEY") or os.getenv("gradium") or ""
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY") or os.getenv("tavily") or ""
VONAGE_API_KEY = os.getenv("VONAGE_API_KEY", "64a4d3bd")
VONAGE_API_SECRET = os.getenv("VONAGE_API_SECRET") or os.getenv("vonage") or ""
CLICKSTACK_OTLP_ENDPOINT = (os.getenv("CLICKSTACK_OTLP_ENDPOINT") or "").strip()
CLICKSTACK_API_KEY = (os.getenv("CLICKSTACK_API_KEY") or "").strip()
F13_API_KEY = (os.getenv("f13-api") or os.getenv("ESPRESSO_API_KEY") or "").strip()
F13_BASE_URL = (os.getenv("f13-base-url") or "https://ls-espresso-openai-yezmxbhcwq-ew.a.run.app/v1").strip().rstrip("/")

_genai_client: Any = None
_tracer: Any = None
_F13_LOCK = threading.Lock()
_F13_LAST_CALL = 0.0


def get_genai_client() -> Any:
    global _genai_client
    if _genai_client is None:
        from google import genai

        _genai_client = genai.Client(api_key=GEMINI_API_KEY)
    return _genai_client


# --- 1. ClickHouse / ClickStack OpenTelemetry (fail-open, never falls back to localhost) ---

def init_telemetry(app: Any = None) -> bool:
    global _tracer
    if not CLICKSTACK_OTLP_ENDPOINT or not CLICKSTACK_API_KEY:
        return False
    if not CLICKSTACK_OTLP_ENDPOINT.startswith(("http://", "https://")):
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        endpoint = CLICKSTACK_OTLP_ENDPOINT.rstrip("/")
        if not endpoint.endswith("/v1/traces"):
            endpoint = f"{endpoint}/v1/traces"

        provider = TracerProvider(
            resource=Resource.create(
                {
                    "service.name": "reonic-site-visit-copilot",
                    "deployment.environment": "development",
                }
            )
        )
        exporter = OTLPSpanExporter(
            endpoint=endpoint,
            headers={"authorization": f"Bearer {CLICKSTACK_API_KEY}"},
        )
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        _tracer = trace.get_tracer("reonic.copilot")
        if app is not None:
            FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
        return True
    except Exception:
        return False


def record_visit_telemetry(state: VisitState, duration_ms: float) -> None:
    if _tracer is None:
        return
    try:
        filled = sum(1 for i in state.items.values() if i.status == "filled")
        conflicts = sum(1 for i in state.items.values() if i.status == "conflict")
        missing = sum(1 for i in state.items.values() if i.status == "missing")
        high_flags = sum(1 for f in state.flags if f.level == "high")
        with _tracer.start_as_current_span("copilot.visit_reconcile") as span:
            span.set_attribute("visit.id", state.visit_id)
            span.set_attribute("checklist.id", state.checklist_id)
            span.set_attribute("items.filled", filled)
            span.set_attribute("items.conflict", conflicts)
            span.set_attribute("items.missing", missing)
            span.set_attribute("flags.high", high_flags)
            span.set_attribute("export_gate.ready", state.export_gate.ready)
            span.set_attribute("duration.ms", round(duration_ms, 1))
    except Exception:
        pass


# --- 2. Checklist Prompt Formatting (schema-agnostic for any Reonic checklist) ---

def format_checklist_for_prompt(checklist: ReonicChecklist) -> tuple[str, str]:
    image_slots: list[str] = []
    questions: list[str] = []
    for b in checklist.blocks:
        for s in b.segments:
            ctx = f"[{b.name} > {s.name}]"
            for it in s.items:
                if it.type == "Image":
                    for p in it.image_parts():
                        desc = f" ({p.description or it.description})" if (p.description or it.description) else ""
                        image_slots.append(
                            f"- item_id={it.id} | part_id={p.id} | slot='{it.title} -> {p.title}'{desc}"
                        )
                elif it.type in ("Radio", "Checkbox"):
                    opts = ", ".join(f"{p['id']}='{p['text']}'" for p in it.parts)
                    questions.append(
                        f"- {ctx} item_id={it.id} ({it.type}): {it.title} | options: [{opts}]"
                    )
                elif it.type == "Freetext":
                    desc = f" ({it.description})" if it.description else ""
                    questions.append(f"- {ctx} item_id={it.id} (Freetext): {it.title}{desc}")
    return "\n".join(image_slots), "\n".join(questions)


def _resize_jpeg_bytes(photo_path: Path, max_dim: int = 1400) -> bytes:
    raw = photo_path.read_bytes()
    with Image.open(io.BytesIO(raw)) as im:
        im = im.convert("RGB")
        im.thumbnail((max_dim, max_dim))
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=85)
        return buf.getvalue()


# --- 3. Gemini Vision, Claim Extraction & Nano Banana Pro Image Gen ---

async def analyze_photo_gemini(
    photo_id: str,
    photo_path: Path,
    checklist: ReonicChecklist,
) -> PhotoObservation:
    img_slots_str, questions_str = format_checklist_for_prompt(checklist)
    raw_bytes = photo_path.read_bytes()
    prompt = f"""You are an expert residential solar PV, electrical, and heat-pump site assessor inspecting ONE site visit photo ({photo_id}).

1. Assign `slot_matches` ONLY to checklist image slots that this photo genuinely documents:
{img_slots_str}

2. Extract `observations` ONLY for checklist questions whose answer is directly visible in THIS photo (never guess unseen values; omit items not visible here). For Radio/Checkbox items, set `part_id` and `value` to the exact option from the list. For Freetext items (like meter number, boiler info, building/outdoor notes), extract concise factual text ONLY if clearly legible:
{questions_str}
Important visual rules:
- Slot precision: Assign close-up tile shots ONLY to `Roof tile` slots, and wide roof/house views to `Roof surfaces` / `Scaffolding` slots.
- Old meter cabinets with porcelain screw-in fuses (Diazed/Neozed), wooden backing boards, or spinning Ferraris meters in tiny enclosures without spare meter/breaker space -> `Meter cabinet replacement` = `Yes`. Modern white multi-row cabinets with DIN-rail MCBs/RCDs and spare bay -> `No`.
- Service connection box (HAK): Utility boxes are normally sealed/closed. Emit `closed_connection_box` ONLY if the box has NO readable amperage label (e.g. 3x 63A / 35A) on the outside. If an exterior label clearly states the fuse rating, do NOT emit `closed_connection_box`.
- Meter / nameplate legibility: Only emit `unreadable_meter_or_nameplate` or set `quality.usable=false` when the photo's primary subject is obscured by flash glare/reflection, severe darkness, motion blur, or a finger/boot blocking key equipment. Never penalize a clear wide room/roof overview just because distant small text isn't legible.
- Be conservative with `hazard_cues` ({list(HAZARD_CUE_VOCAB)}): emit `scaffolding_blocked` ONLY when a glass conservatory, steep drop, or structure directly blocks scaffolding under the eaves (not ordinary garden plants/patios); emit `narrow_passage_or_low_ceiling` ONLY when a passage/stairwell is visibly cramped (<75 cm) or ceiling is <2.05 m.
- If you see a critical physical, structural, utility-equipment, or legal/permit blocker NOT covered by `hazard_cues` (for example: visible restriction signs/plaques, non-boiler utility transfer equipment, structural damage/rot, or severe boundary proximity that would complicate or block installation), describe it concisely in `unlisted_hazard`; otherwise set `unlisted_hazard` to null.
"""
    prompt_sig = prompt.replace(photo_id, "PHOTO")
    cache_key = hashlib.sha256(raw_bytes + prompt_sig.encode() + GEMINI_MODEL.encode()).hexdigest()[:24]
    cache_file = CACHE_DIR / f"vision_{cache_key}.json"
    if cache_file.exists():
        cached = PhotoObservation.model_validate_json(cache_file.read_text())
        return cached.model_copy(update={"photo_id": photo_id})

    jpeg_bytes = await asyncio.to_thread(_resize_jpeg_bytes, photo_path)
    b64_img = base64.b64encode(jpeg_bytes).decode("utf-8")

    def _call() -> str:
        client = get_genai_client()
        interaction = client.interactions.create(
            model=GEMINI_MODEL,
            input=[
                {"type": "text", "text": prompt},
                {"type": "image", "data": b64_img, "mime_type": "image/jpeg"},
            ],
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": PhotoObservation.model_json_schema(),
            },
            store=False,
        )
        return interaction.output_text

    out_text = await asyncio.to_thread(_call)
    obs = PhotoObservation.model_validate_json(out_text).model_copy(update={"photo_id": photo_id})
    cache_file.write_text(obs.model_dump_json(indent=2))
    return obs


async def extract_claims_gemini(
    transcript: ReonicTranscript,
    checklist: ReonicChecklist,
) -> Stage2Extraction:
    if not transcript.segments:
        return Stage2Extraction()

    img_slots_str, questions_str = format_checklist_for_prompt(checklist)
    formatted_lines = []
    for idx, seg in enumerate(transcript.segments):
        m, s = divmod(int(round(seg.timeSeconds)), 60)
        tag = f" ({seg.source_type})" if seg.source_type != "transcript" else ""
        formatted_lines.append(f"[{idx} | {m:02d}:{s:02d} | {seg.speaker}{tag}] {seg.text}")
    transcript_block = "\n".join(formatted_lines)

    cache_key = hashlib.sha256(
        transcript_block.encode() + img_slots_str.encode() + questions_str.encode() + GEMINI_MODEL.encode()
    ).hexdigest()[:24]
    cache_file = CACHE_DIR / f"claims_{cache_key}.json"
    if cache_file.exists():
        return Stage2Extraction.model_validate_json(cache_file.read_text())

    prompt = f"""You are analyzing a site-visit conversation transcript (plus any appended consultant voice notes or homeowner emails) to fill a Reonic installer checklist.

Checklist Questions:
{questions_str}

Checklist Image Slots (for detecting spoken photo promises):
{img_slots_str}

Rules:
1. Extract `claims` ONLY when the conversation states information answering a checklist question. Never invent answers.
2. For Radio and Checkbox items, set `part_id` and `value` to the exact matching option.
3. Self-corrections within the conversation: Real conversations evolve (e.g., customer initially says 'as soon as possible' then concludes 'in 4-6 months' after hearing pricing; homeowner guesses 40 degrees then reads 35 degrees off an invoice; one spouse says 'no PV' then the other recalls a plug-in balcony solar kit; homeowner says 'one meter' then consultant spots a second active meter). Emit ONLY the FINAL resolved conversational truth, citing the decisive `segment_index`, `time_seconds`, and a short verbatim `quote` (<= 25 words). Note: Consultant voice notes or follow-up emails at the end override earlier spoken guesses.
4. Set `hedged=true` ONLY when the speaker remains genuinely unsure ('maybe', 'I'd have to look', 'honestly can't say').
5. Populate `photo_promises` whenever a speaker explicitly mentions taking a photo of a specific Image slot during the visit (e.g. 'Let me get a picture of the nameplate', 'Photo of 1.8.0 reading', 'I'll photograph the service connection box closed').
6. Populate `transcript_hazards` using ONLY applicable cues from {list(HAZARD_CUE_VOCAB)} (e.g., cellar ceiling <2.10m or tight doorway -> `narrow_passage_or_low_ceiling`; oil tanks to pump out -> `oil_tank_disposal_needed`; R290 drainage shaft/window within 1m -> `r290_shaft_or_window_within_1m`; balcony solar -> `existing_pv_or_balcony_solar`). Put any critical non-listed site blocker mentioned in speech into `unlisted_transcript_hazard` (else null).

Transcript:
{transcript_block}
"""

    def _call() -> str:
        client = get_genai_client()
        interaction = client.interactions.create(
            model=GEMINI_MODEL,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": Stage2Extraction.model_json_schema(),
            },
            store=False,
        )
        return interaction.output_text

    out_text = await asyncio.to_thread(_call)
    res = Stage2Extraction.model_validate_json(out_text)
    cache_file.write_text(res.model_dump_json(indent=2))
    return res


def generate_nano_banana_pro_image(prompt: str, out_path: Path) -> Path:
    """Generates a realistic test photo using Nano Banana Pro (gemini-3-pro-image)."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists() and out_path.stat().st_size > 1000:
        return out_path

    client = get_genai_client()
    interaction = client.interactions.create(
        model=GEMINI_IMAGE_MODEL,
        input=prompt,
        store=False,
    )
    img_bytes: bytes | None = None
    if getattr(interaction, "output_image", None) and interaction.output_image.data:
        img_bytes = base64.b64decode(interaction.output_image.data)
    else:
        for step in getattr(interaction, "steps", []) or []:
            if getattr(step, "type", None) == "model_output":
                for block in getattr(step, "content", []) or []:
                    if getattr(block, "type", None) == "image" and getattr(block, "data", None):
                        img_bytes = base64.b64decode(block.data)
                        break

    if not img_bytes:
        raise RuntimeError(f"Nano Banana Pro ({GEMINI_IMAGE_MODEL}) returned no image bytes.")

    with Image.open(io.BytesIO(img_bytes)) as im:
        im = im.convert("RGB")
        im.save(out_path, format="JPEG", quality=90)
    return out_path


# --- 4. Gradium Speech-to-Text (post-visit consultant voice notes) ---

async def transcribe_voice_note_gradium(audio_bytes: bytes, ext: str = "wav") -> str:
    if not GRADIUM_API_KEY:
        raise RuntimeError("GRADIUM_API_KEY / gradium key not configured in .env")
    import gradium

    fmt = ext.lower().lstrip(".")
    if fmt not in ("wav", "pcm", "opus"):
        fmt = "wav"

    client = gradium.GradiumClient(api_key=GRADIUM_API_KEY)
    result = await client.stt(
        setup={
            "model_name": "default",
            "input_format": fmt,
            "json_config": {"language": "en"},
        },
        audio=audio_bytes,
    )
    return (result.text or "").strip()


# --- 5. Tavily Regulatory Citation Lookup (cached, fail-open) ---

TAVILY_CACHE_FILE = CACHE_DIR / "tavily_citations.json"

RULE_TAVILY_QUERIES: dict[str, str] = {
    "possible_asbestos": "TRGS 519 Germany photovoltaic installation on asbestos corrugated cement roof prohibited rules",
    "meter_cabinet_replacement": "VDE-AR-N 4100 Germany meter cabinet upgrade requirements solar PV heat pump SLS surge protection",
    "r290_safety_zone": "R290 propane heat pump Germany 1m safety zone Schutzbereich basement window drainage shaft",
}


async def lookup_tavily_citation(query: str) -> tuple[str | None, str | None]:
    if not query.strip():
        return None, None

    cache: dict[str, list[str | None]] = {}
    if TAVILY_CACHE_FILE.exists():
        try:
            cache = json.loads(TAVILY_CACHE_FILE.read_text())
        except Exception:
            cache = {}

    if query in cache:
        entry = cache[query]
        return entry[0], entry[1]

    if not TAVILY_API_KEY:
        return None, None

    try:
        async with httpx.AsyncClient(timeout=8.0) as http:
            resp = await http.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {TAVILY_API_KEY}"},
                json={"query": query, "search_depth": "basic", "max_results": 3},
            )
            resp.raise_for_status()
            results = resp.json().get("results", [])
            if results:
                top = results[0]
                title = top.get("title") or "Regulatory guidance"
                url = top.get("url")
                cache[query] = [title, url]
                TAVILY_CACHE_FILE.write_text(json.dumps(cache, indent=2))
                return title, url
    except Exception:
        pass
    return None, None


# --- 6. Vonage SMS (Consultant Arrival 2FA + Ask Homeowner for Missing Info) ---

def send_vonage_sms(to_number: str, text: str, dry_run: bool = False) -> dict[str, Any]:
    clean_to = "".join(ch for ch in to_number if ch.isdigit())
    if dry_run or not VONAGE_API_SECRET:
        return {
            "sent": False,
            "mode": "dry_run" if dry_run else "no_credentials",
            "to": clean_to,
            "text": text,
        }
    try:
        from vonage import Auth, Vonage
        from vonage_messages import Sms

        client = Vonage(Auth(api_key=VONAGE_API_KEY, api_secret=VONAGE_API_SECRET))
        response = client.messages.send(
            Sms(
                to=clean_to,
                from_="Vonage APIs",
                text=text,
            )
        )
        msg_uuid = getattr(response, "message_uuid", str(response))
        return {"sent": True, "mode": "live", "message_uuid": msg_uuid, "to": clean_to, "text": text}
    except Exception as exc:
        return {"sent": False, "mode": "error", "error": str(exc), "to": clean_to, "text": text}


# --- 7. F13 Espresso Vector SVG Generation (rate-limited <= 2 req/s, disk-cached) ---

def _extract_svg_fragment(raw: str) -> str | None:
    m = re.search(r"<svg\b[\s\S]*?</svg>", raw, flags=re.IGNORECASE)
    return m.group(0).strip() if m else None


def generate_f13_svg(
    prompt: str,
    fallback_svg: str,
    diagram_path: Path | None = None,
    allow_live: bool = False,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Serve pre-generated / cached F13 Espresso SVG (0 live API calls by default).
    Only hits F13 live when allow_live=True, enforcing >=0.6s spacing (< 2 calls/sec)."""
    global _F13_LAST_CALL

    if not force_refresh and diagram_path is not None and diagram_path.exists():
        text = diagram_path.read_text(encoding="utf-8")
        if "<svg" in text:
            return {"svg": text, "source": "f13_espresso", "cached": True}

    h = hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:24]
    cache_file = CACHE_DIR / f"f13_{h}.svg"
    if not force_refresh and cache_file.exists():
        text = cache_file.read_text(encoding="utf-8")
        if "<svg" in text:
            if diagram_path is not None and not diagram_path.exists():
                diagram_path.parent.mkdir(parents=True, exist_ok=True)
                diagram_path.write_text(text, encoding="utf-8")
            return {"svg": text, "source": "f13_espresso", "cached": True}

    if not allow_live or not F13_API_KEY:
        return {"svg": fallback_svg, "source": "fallback", "cached": False}

    try:
        with _F13_LOCK:
            elapsed = time.monotonic() - _F13_LAST_CALL
            if elapsed < 0.65:
                time.sleep(0.65 - elapsed)
            _F13_LAST_CALL = time.monotonic()

        with httpx.Client(timeout=180.0) as http:
            resp = http.post(
                f"{F13_BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {F13_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "espresso",
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            svg = _extract_svg_fragment(content)
            if svg:
                cache_file.write_text(svg, encoding="utf-8")
                if diagram_path is not None:
                    diagram_path.parent.mkdir(parents=True, exist_ok=True)
                    diagram_path.write_text(svg, encoding="utf-8")
                return {"svg": svg, "source": "f13_espresso", "cached": False}
    except Exception:
        pass

    return {"svg": fallback_svg, "source": "fallback", "cached": False}
