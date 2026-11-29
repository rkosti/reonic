from __future__ import annotations

import base64
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CARDS_DIR = ROOT / "data" / "demo_video" / "cards"


def _img_data_uri(rel_path: str) -> str:
    p = ROOT / rel_path
    if not p.exists():
        return ""
    mime = "image/jpeg" if p.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def render_intro_card_html() -> str:
    asbestos_uri = _img_data_uri("Images/Gemini_Generated_Image_1l7ird1l7ird1l7i.jpeg")
    cabinet_uri = _img_data_uri("Images/Gemini_Generated_Image_j2dsl7j2dsl7j2ds.jpeg")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    background: radial-gradient(circle at 18% 22%, #17344d 0%, #0f2230 55%, #091520 100%);
    color: #f8fafc;
  }}
  .grid-bg {{
    position: fixed; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, 0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, 0.06) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  .wrap {{
    position: relative; z-index: 2;
    width: 100%; height: 100%;
    padding: 88px 104px 156px;
    display: grid;
    grid-template-columns: 1.15fr 0.85fr;
    gap: 64px;
    align-items: center;
  }}
  .eyebrow {{
    display: inline-flex; align-items: center; gap: 12px;
    padding: 10px 20px; border-radius: 999px;
    background: rgba(16, 185, 129, 0.14); border: 1px solid rgba(16, 185, 129, 0.4);
    color: #6ee7b7; font-size: 20px; font-weight: 700; letter-spacing: 0.04em;
    text-transform: uppercase;
    animation: rise 0.6s ease-out both;
  }}
  .dot {{ width: 12px; height: 12px; border-radius: 50%; background: #10b981; box-shadow: 0 0 16px #10b981; }}
  h1 {{
    margin-top: 28px;
    font-size: 74px; line-height: 1.06; letter-spacing: -0.03em; font-weight: 800;
    animation: rise 0.7s 0.15s ease-out both;
  }}
  h1 span {{ color: #34d399; }}
  .sub {{
    margin-top: 26px;
    font-size: 28px; line-height: 1.48; color: #cbd5e1; max-width: 820px;
    animation: rise 0.7s 0.3s ease-out both;
  }}
  .stats {{
    margin-top: 42px;
    display: flex; gap: 22px;
    animation: rise 0.7s 0.45s ease-out both;
  }}
  .stat {{
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 18px;
    padding: 22px 26px;
    min-width: 240px;
  }}
  .stat .num {{ font-size: 40px; font-weight: 800; color: #f87171; letter-spacing: -0.02em; }}
  .stat.good .num {{ color: #34d399; }}
  .stat .lbl {{ margin-top: 6px; font-size: 18px; color: #cbd5e1; font-weight: 500; }}

  .right {{
    display: flex; flex-direction: column; gap: 24px;
    animation: slideIn 0.8s 0.25s ease-out both;
  }}
  .photo-card {{
    position: relative;
    border-radius: 22px; overflow: hidden;
    border: 1px solid rgba(148, 163, 184, 0.3);
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
    height: 360px;
    background: #1e293b;
  }}
  .photo-card img {{
    width: 100%; height: 100%; object-fit: cover;
    transform: scale(1.03);
    animation: kenBurns 10s ease-in-out infinite alternate;
  }}
  .tag {{
    position: absolute; left: 20px; bottom: 20px;
    padding: 10px 18px; border-radius: 12px;
    background: rgba(15, 23, 42, 0.88);
    border: 1px solid rgba(248, 113, 113, 0.55);
    color: #fecaca; font-size: 19px; font-weight: 700;
    backdrop-filter: blur(8px);
  }}
  @keyframes rise {{ from {{ opacity: 0; transform: translateY(18px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes slideIn {{ from {{ opacity: 0; transform: translateX(28px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes kenBurns {{ from {{ transform: scale(1.02); }} to {{ transform: scale(1.09); }} }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="wrap">
    <div>
      <div class="eyebrow"><span class="dot"></span>Big Berlin Hack 2026 · Reonic Track</div>
      <h1>Reonic Site Visit <span>Copilot</span></h1>
      <p class="sub">
        Turn unsorted basement photos and 30-minute home visits into evidence-backed <strong>h360Offer</strong> checklists — catching €3,500+ blockers before installation day.
      </p>
      <div class="stats">
        <div class="stat">
          <div class="num">35 min</div>
          <div class="lbl">Manual post-visit admin</div>
        </div>
        <div class="stat">
          <div class="num">€3,500+</div>
          <div class="lbl">Missed site surprises</div>
        </div>
        <div class="stat good">
          <div class="num">0 ms</div>
          <div class="lbl">Deterministic rules</div>
        </div>
      </div>
    </div>
    <div class="right">
      <div class="photo-card">
        <img src="{asbestos_uri}" alt="Asbestos corrugated roof" />
        <div class="tag">⚠ Possible Asbestos Roof · TRGS 519 (€4,000)</div>
      </div>
      <div class="photo-card">
        <img src="{cabinet_uri}" alt="Outdated meter cabinet" />
        <div class="tag">⚠ Outdated Diazed Screw Fuses · VDE-AR-N 4100 (€3,500)</div>
      </div>
    </div>
  </div>
</body>
</html>"""


def render_outro_card_html() -> str:
    partners = [
        ("Google DeepMind", "Gemini 4 Vision + Nano Banana Pro"),
        ("Gradium", "Post-Visit STT & Demo TTS"),
        ("Tavily", "Live TRGS 519 & VDE Citations"),
        ("Vonage", "2FA Arrival & Homeowner SMS"),
        ("F13 Espresso", "Editable Vector SVG Analytics"),
        ("ClickHouse", "ClickStack OpenTelemetry"),
    ]
    partner_html = "".join(
        f'<div class="p-card"><div class="p-name">{name}</div><div class="p-role">{role}</div></div>'
        for name, role in partners
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1920px; height: 1080px; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    background: radial-gradient(circle at 80% 20%, #143642 0%, #0f2230 58%, #091520 100%);
    color: #f8fafc;
  }}
  .grid-bg {{
    position: fixed; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, 0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, 0.06) 1px, transparent 1px);
    background-size: 64px 64px;
  }}
  .wrap {{
    position: relative; z-index: 2;
    width: 100%; height: 100%;
    padding: 84px 116px 168px;
    display: flex; flex-direction: column; justify-content: center; gap: 40px;
  }}
  .eyebrow {{
    display: inline-flex; align-items: center; gap: 12px; width: fit-content;
    padding: 10px 20px; border-radius: 999px;
    background: rgba(16, 185, 129, 0.14); border: 1px solid rgba(16, 185, 129, 0.4);
    color: #6ee7b7; font-size: 20px; font-weight: 700; letter-spacing: 0.04em;
    text-transform: uppercase;
    animation: rise 0.55s ease-out both;
  }}
  h1 {{
    font-size: 68px; line-height: 1.08; letter-spacing: -0.03em; font-weight: 800;
    animation: rise 0.65s 0.12s ease-out both;
  }}
  h1 span {{ color: #34d399; }}
  .metrics {{
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px;
    animation: rise 0.65s 0.25s ease-out both;
  }}
  .m-card {{
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(52, 211, 153, 0.3);
    border-radius: 20px;
    padding: 30px 32px;
  }}
  .m-big {{ font-size: 50px; font-weight: 800; color: #34d399; letter-spacing: -0.03em; }}
  .m-title {{ margin-top: 8px; font-size: 22px; font-weight: 700; color: #f8fafc; }}
  .m-desc {{ margin-top: 8px; font-size: 18px; color: #cbd5e1; line-height: 1.4; }}

  .partners-lbl {{
    font-size: 16px; text-transform: uppercase; letter-spacing: 0.1em;
    color: #94a3b8; font-weight: 700; margin-bottom: -20px;
    animation: rise 0.65s 0.35s ease-out both;
  }}
  .partners {{
    display: grid; grid-template-columns: repeat(6, 1fr); gap: 16px;
    animation: rise 0.65s 0.42s ease-out both;
  }}
  .p-card {{
    background: rgba(15, 23, 42, 0.72);
    border: 1px solid rgba(148, 163, 184, 0.22);
    border-radius: 14px;
    padding: 18px 16px;
  }}
  .p-name {{ font-size: 18px; font-weight: 700; color: #f1f5f9; }}
  .p-role {{ margin-top: 4px; font-size: 14px; color: #94a3b8; line-height: 1.35; }}

  @keyframes rise {{ from {{ opacity: 0; transform: translateY(16px); }} to {{ opacity: 1; transform: none; }} }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="wrap">
    <div class="eyebrow">Reonic Site Visit Copilot · Big Berlin Hack 2026</div>
    <h1>More megawatts installed — <span>zero installation-day surprises</span></h1>
    <div class="metrics">
      <div class="m-card">
        <div class="m-big">35 → 3 min</div>
        <div class="m-title">Exception-First Review</div>
        <div class="m-desc">Native Reonic h360Offer schema — planners only confirm flagged conflicts &amp; gaps.</div>
      </div>
      <div class="m-card">
        <div class="m-big">€8,700</div>
        <div class="m-title">Surprises Caught Early</div>
        <div class="m-desc">Asbestos roof, Diazed cabinet &amp; bridging scaffolding caught before quoting.</div>
      </div>
      <div class="m-card">
        <div class="m-big">100.0%</div>
        <div class="m-title">Untouched Holdout + OOD</div>
        <div class="m-desc">98.3% Dev accuracy · 100% recall on unseen Denkmalschutz &amp; Fernwärme traps.</div>
      </div>
    </div>
    <div class="partners-lbl">Powered By</div>
    <div class="partners">{partner_html}</div>
  </div>
</body>
</html>"""


def write_cards() -> tuple[Path, Path]:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    intro_path = CARDS_DIR / "01_intro.html"
    outro_path = CARDS_DIR / "08_outro.html"
    intro_path.write_text(render_intro_card_html(), encoding="utf-8")
    outro_path.write_text(render_outro_card_html(), encoding="utf-8")
    return intro_path, outro_path
