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
    asbestos_uri = _img_data_uri("Images/Gemini_Generated_Image_j2dsl7j2dsl7j2ds.jpeg")
    cabinet_uri = _img_data_uri("Images/Gemini_Generated_Image_1l7ird1l7ird1l7i.jpeg")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    background: radial-gradient(circle at 22% 14%, #17344d 0%, #0f2230 55%, #091520 100%);
    color: #f8fafc;
  }}
  .grid-bg {{
    position: fixed; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, 0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, 0.06) 1px, transparent 1px);
    background-size: 56px 56px;
  }}
  .wrap {{
    position: relative; z-index: 2;
    width: 100%; height: 100%;
    padding: 96px 68px 84px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 36px;
  }}
  .eyebrow {{
    display: inline-flex; align-items: center; gap: 12px; width: fit-content;
    padding: 12px 24px; border-radius: 999px;
    background: rgba(16, 185, 129, 0.16); border: 1px solid rgba(16, 185, 129, 0.45);
    color: #6ee7b7; font-size: 22px; font-weight: 700; letter-spacing: 0.04em;
    text-transform: uppercase;
    animation: rise 0.55s ease-out both;
  }}
  .dot {{ width: 13px; height: 13px; border-radius: 50%; background: #10b981; box-shadow: 0 0 16px #10b981; }}
  h1 {{
    margin-top: 28px;
    font-size: 86px; line-height: 1.04; letter-spacing: -0.03em; font-weight: 800;
    animation: rise 0.65s 0.12s ease-out both;
  }}
  h1 span {{ color: #34d399; }}
  .sub {{
    margin-top: 26px;
    font-size: 31px; line-height: 1.46; color: #cbd5e1;
    animation: rise 0.65s 0.24s ease-out both;
  }}
  .stats {{
    margin-top: 38px;
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px;
    animation: rise 0.65s 0.36s ease-out both;
  }}
  .stat {{
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 22px;
    padding: 24px 22px;
  }}
  .stat .num {{ font-size: 44px; font-weight: 800; color: #f87171; letter-spacing: -0.02em; }}
  .stat.good .num {{ color: #34d399; }}
  .stat .lbl {{ margin-top: 8px; font-size: 19px; color: #cbd5e1; font-weight: 500; }}

  .photos {{
    display: flex; flex-direction: column; gap: 26px;
    animation: rise 0.75s 0.28s ease-out both;
  }}
  .photo-card {{
    position: relative;
    border-radius: 26px; overflow: hidden;
    border: 1px solid rgba(148, 163, 184, 0.32);
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
    height: 410px;
    background: #1e293b;
  }}
  .photo-card img {{
    width: 100%; height: 100%; object-fit: cover;
    transform: scale(1.03);
    animation: kenBurns 10s ease-in-out infinite alternate;
  }}
  .tag {{
    position: absolute; left: 22px; bottom: 22px; right: 22px;
    padding: 14px 20px; border-radius: 14px;
    background: rgba(15, 23, 42, 0.88);
    border: 1px solid rgba(248, 113, 113, 0.55);
    color: #fecaca; font-size: 22px; font-weight: 700;
    backdrop-filter: blur(8px);
  }}
  @keyframes rise {{ from {{ opacity: 0; transform: translateY(18px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes kenBurns {{ from {{ transform: scale(1.02); }} to {{ transform: scale(1.08); }} }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="wrap">
    <div>
      <div class="eyebrow"><span class="dot"></span>Big Berlin Hack 2026 · Mobile Field Copilot</div>
      <h1>Reonic Field <span>Copilot</span></h1>
      <p class="sub">
        Phone-first AI site-visit workflow: snap photos, record voice notes, and turn messy home visits into verified <strong>h360Offer</strong> checklists.
      </p>
      <div class="stats">
        <div class="stat">
          <div class="num">35 min</div>
          <div class="lbl">Manual admin</div>
        </div>
        <div class="stat">
          <div class="num">€8,700+</div>
          <div class="lbl">Caught early</div>
        </div>
        <div class="stat good">
          <div class="num">0 ms</div>
          <div class="lbl">Python rules</div>
        </div>
      </div>
    </div>
    <div class="photos">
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
        ("Google DeepMind", "Gemini 4 Vision & Reasoning"),
        ("Gradium", "Field Audio STT & Demo TTS"),
        ("Tavily", "Live TRGS 519 & VDE Citations"),
        ("Vonage", "2FA Arrival & Homeowner SMS"),
        ("ClickHouse", "ClickStack OpenTelemetry"),
        ("Reonic Mobile", "Phone-First UI & Live SVGs"),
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
    width: 1080px; height: 1920px; overflow: hidden;
    font-family: -apple-system, BlinkMacSystemFont, 'Inter', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    background: radial-gradient(circle at 80% 18%, #143642 0%, #0f2230 58%, #091520 100%);
    color: #f8fafc;
  }}
  .grid-bg {{
    position: fixed; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, 0.06) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, 0.06) 1px, transparent 1px);
    background-size: 56px 56px;
  }}
  .wrap {{
    position: relative; z-index: 2;
    width: 100%; height: 100%;
    padding: 108px 68px 96px;
    display: flex; flex-direction: column; justify-content: center; gap: 42px;
  }}
  .eyebrow {{
    display: inline-flex; align-items: center; gap: 12px; width: fit-content;
    padding: 12px 24px; border-radius: 999px;
    background: rgba(16, 185, 129, 0.16); border: 1px solid rgba(16, 185, 129, 0.45);
    color: #6ee7b7; font-size: 22px; font-weight: 700; letter-spacing: 0.04em;
    text-transform: uppercase;
    animation: rise 0.55s ease-out both;
  }}
  h1 {{
    font-size: 78px; line-height: 1.07; letter-spacing: -0.03em; font-weight: 800;
    animation: rise 0.65s 0.12s ease-out both;
  }}
  h1 span {{ color: #34d399; }}
  .metrics {{
    display: flex; flex-direction: column; gap: 22px;
    animation: rise 0.65s 0.24s ease-out both;
  }}
  .m-card {{
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(52, 211, 153, 0.32);
    border-radius: 24px;
    padding: 32px 34px;
  }}
  .m-big {{ font-size: 56px; font-weight: 800; color: #34d399; letter-spacing: -0.03em; }}
  .m-title {{ margin-top: 8px; font-size: 26px; font-weight: 700; color: #f8fafc; }}
  .m-desc {{ margin-top: 8px; font-size: 21px; color: #cbd5e1; line-height: 1.4; }}

  .partners-lbl {{
    font-size: 18px; text-transform: uppercase; letter-spacing: 0.12em;
    color: #94a3b8; font-weight: 700; margin-bottom: -20px;
    animation: rise 0.65s 0.34s ease-out both;
  }}
  .partners {{
    display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px;
    animation: rise 0.65s 0.42s ease-out both;
  }}
  .p-card {{
    background: rgba(15, 23, 42, 0.76);
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 18px;
    padding: 22px 22px;
  }}
  .p-name {{ font-size: 22px; font-weight: 700; color: #f1f5f9; }}
  .p-role {{ margin-top: 6px; font-size: 17px; color: #94a3b8; line-height: 1.35; }}

  @keyframes rise {{ from {{ opacity: 0; transform: translateY(16px); }} to {{ opacity: 1; transform: none; }} }}
</style>
</head>
<body>
  <div class="grid-bg"></div>
  <div class="wrap">
    <div class="eyebrow">Reonic Field Copilot · Big Berlin Hack 2026</div>
    <h1>More megawatts installed — <span>zero installation-day surprises</span></h1>
    <div class="metrics">
      <div class="m-card">
        <div class="m-big">35 → 3 min</div>
        <div class="m-title">Phone-First Field Workflow</div>
        <div class="m-desc">48px touch targets, rear camera capture, bottom tab bar &amp; native Reonic h360Offer schema.</div>
      </div>
      <div class="m-card">
        <div class="m-big">€8,700+</div>
        <div class="m-title">Surprises Caught Early</div>
        <div class="m-desc">Asbestos roof, Diazed screw-fuse cabinet &amp; blocked scaffolding flagged with Tavily rules.</div>
      </div>
      <div class="m-card">
        <div class="m-big">100.0%</div>
        <div class="m-title">Untouched Holdout + OOD</div>
        <div class="m-desc">98.3% Dev accuracy · 100% recall on unseen Denkmalschutz &amp; Fernwärme sites.</div>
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
