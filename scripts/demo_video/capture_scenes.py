from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from scripts.demo_video.cards import write_cards

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "demo_video"
CLIPS_DIR = OUT_DIR / "clips"
QA_DIR = OUT_DIR / "qa_frames"
MANIFEST_PATH = OUT_DIR / "manifest.json"
CLIPS_MANIFEST_PATH = OUT_DIR / "clips_manifest.json"

BASE_URL = os.getenv("DEMO_BASE_URL", "http://127.0.0.1:8000")
# True 9:16 Portrait 1080x1920 video:
# - Title cards render natively at 1080x1920 (DPR=1)
# - Phone-first UI renders at 540x960 CSS logical px x DPR=2 -> crisp retina 1080x1920 edge-to-edge!
VIDEO_SIZE = {"width": 1080, "height": 1920}
CARD_VIEWPORT = {"width": 1080, "height": 1920}
MOBILE_VIEWPORT = {"width": 540, "height": 960}

DIRECTOR_INIT_SCRIPT = r"""
(() => {
  if (window.__demoInstalled) return;
  window.__demoInstalled = true;

  function ensureOverlay() {
    if (document.getElementById('__demo_cursor')) return;
    const style = document.createElement('style');
    style.textContent = `
      html { scroll-behavior: smooth; }
      .app-shell, .bottom-nav-inner, .sheet { max-width: 540px !important; }
      @media (max-width: 640px) {
        .wrap { padding: 16px !important; }
        .kpis { grid-template-columns: 1fr 1fr !important; }
      }
      #__demo_cursor {
        position: fixed; left: 270px; top: 480px; width: 26px; height: 26px;
        pointer-events: none; z-index: 999999; transform: translate(-13px, -13px);
        border-radius: 50%;
        border: 3px solid #059669;
        background: rgba(16, 185, 129, 0.28);
        transition: left 0.38s cubic-bezier(0.22, 1, 0.36, 1), top 0.38s cubic-bezier(0.22, 1, 0.36, 1), transform 0.12s ease;
        box-shadow: 0 3px 10px rgba(15, 23, 42, 0.25);
      }
      .__demo_ripple {
        position: fixed; width: 20px; height: 20px; border-radius: 50%;
        border: 3px solid #10b981; background: rgba(16, 185, 129, 0.28);
        pointer-events: none; z-index: 999998; transform: translate(-50%, -50%) scale(0.5);
        animation: __demoRippleAnim 0.55s ease-out forwards;
      }
      @keyframes __demoRippleAnim { to { transform: translate(-50%, -50%) scale(2.9); opacity: 0; } }
    `;
    document.head.appendChild(style);
    const cur = document.createElement('div');
    cur.id = '__demo_cursor';
    document.body.appendChild(cur);
  }

  window.__demo = {
    moveToPoint(x, y) {
      ensureOverlay();
      const cur = document.getElementById('__demo_cursor');
      cur.style.left = `${x}px`;
      cur.style.top = `${y}px`;
    },
    ripple(x, y) {
      ensureOverlay();
      const cur = document.getElementById('__demo_cursor');
      cur.style.transform = 'translate(-13px, -13px) scale(0.75)';
      setTimeout(() => { cur.style.transform = 'translate(-13px, -13px) scale(1)'; }, 130);
      const r = document.createElement('div');
      r.className = '__demo_ripple';
      r.style.left = `${x}px`;
      r.style.top = `${y}px`;
      document.body.appendChild(r);
      setTimeout(() => r.remove(), 600);
    },
  };
  window.addEventListener('DOMContentLoaded', ensureOverlay);
})();
"""


def _server_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/api/bootstrap", timeout=2.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def _ensure_server() -> subprocess.Popen[bytes] | None:
    if _server_ready(BASE_URL):
        print(f"[Capture] Reusing running server at {BASE_URL}")
        return None
    print(f"[Capture] Starting local uvicorn at {BASE_URL}...")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(40):
        if _server_ready(BASE_URL):
            print("[Capture] Local uvicorn ready.")
            return proc
        time.sleep(0.25)
    proc.terminate()
    raise RuntimeError("Failed to start local uvicorn server on 127.0.0.1:8000")


async def _sleep_until(t0: float, target_elapsed_s: float) -> None:
    remaining = target_elapsed_s - (time.monotonic() - t0)
    if remaining > 0:
        await asyncio.sleep(remaining)


async def _glide_and_click(page: Page, locator_str: str, nth: int = 0, pre_ms: int = 400, post_ms: int = 240) -> None:
    loc = page.locator(locator_str).nth(nth)
    await loc.wait_for(state="visible", timeout=15000)
    await loc.scroll_into_view_if_needed()
    await asyncio.sleep(0.16)
    box = await loc.bounding_box()
    if box:
        cx = box["x"] + box["width"] * 0.5
        cy = box["y"] + box["height"] * 0.5
        await page.evaluate("([x, y]) => window.__demo && window.__demo.moveToPoint(x, y)", [cx, cy])
        await asyncio.sleep(pre_ms / 1000.0)
        await page.evaluate("([x, y]) => window.__demo && window.__demo.ripple(x, y)", [cx, cy])
        await asyncio.sleep(0.08)
    await loc.click()
    await asyncio.sleep(post_ms / 1000.0)


async def _glide_hover(page: Page, locator_str: str, nth: int = 0, wait_ms: int = 480) -> None:
    loc = page.locator(locator_str).nth(nth)
    if await loc.count() == 0:
        return
    await loc.scroll_into_view_if_needed()
    await asyncio.sleep(0.14)
    box = await loc.bounding_box()
    if box:
        cx = box["x"] + box["width"] * 0.5
        cy = box["y"] + box["height"] * 0.5
        await page.evaluate("([x, y]) => window.__demo && window.__demo.moveToPoint(x, y)", [cx, cy])
    await asyncio.sleep(wait_ms / 1000.0)


async def _new_recording_context(browser: Browser, with_cursor: bool = True, is_card: bool = False) -> tuple[BrowserContext, Page]:
    if is_card:
        ctx = await browser.new_context(
            viewport=CARD_VIEWPORT,
            device_scale_factor=1,
            record_video_dir=str(CLIPS_DIR),
            record_video_size=CARD_VIEWPORT,
            accept_downloads=True,
        )
    else:
        # Match viewport & record_video_size 1:1 (540x960 @ DPR=1) so Chromium fills 100% edge-to-edge
        # with zero gray quadrants; FFmpeg Lanczos-scales 2x cleanly to full 1080x1920 portrait!
        ctx = await browser.new_context(
            viewport=MOBILE_VIEWPORT,
            device_scale_factor=1,
            is_mobile=True,
            has_touch=True,
            record_video_dir=str(CLIPS_DIR),
            record_video_size=MOBILE_VIEWPORT,
            accept_downloads=True,
        )
    if with_cursor:
        await ctx.add_init_script(DIRECTOR_INIT_SCRIPT)
    page = await ctx.new_page()
    return ctx, page


async def _finalize_video(ctx: BrowserContext, page: Page, dest_name: str) -> Path:
    vid = page.video
    await page.close()
    await ctx.close()
    if vid is None:
        raise RuntimeError(f"Playwright video missing for {dest_name}")
    raw_path = Path(await vid.path())
    dest = CLIPS_DIR / dest_name
    if dest.exists():
        dest.unlink()
    shutil.move(str(raw_path), str(dest))
    return dest


async def _capture_card(browser: Browser, html_path: Path, duration_s: float, dest_name: str, qa_name: str) -> dict[str, Any]:
    ctx, page = await _new_recording_context(browser, with_cursor=False, is_card=True)
    await page.goto(html_path.as_uri(), wait_until="load")
    rec_start = time.monotonic()
    await asyncio.sleep(min(1.6, duration_s * 0.4))
    await page.screenshot(path=str(QA_DIR / qa_name))
    await _sleep_until(rec_start, duration_s + 0.35)
    clip = await _finalize_video(ctx, page, dest_name)
    return {"clip": str(clip.relative_to(ROOT)), "start_s": 0.0, "end_s": round(duration_s, 3)}


async def _capture_becker_cutaway(browser: Browser, duration_s: float) -> dict[str, Any]:
    """Mobile UI recording of Mr. Becker (dev_02) highlighting Check Camera Roll badge."""
    rec_t0 = time.monotonic()
    ctx, page = await _new_recording_context(browser, with_cursor=True)
    await page.goto(BASE_URL, wait_until="networkidle")
    await page.wait_for_selector(".scenario-card", timeout=15000)
    await page.locator(".scenario-card").nth(1).click()
    await page.locator("#btn-analyze").click()
    await page.wait_for_selector("#view-2.active", timeout=60000)
    await page.wait_for_selector("#missing-list .action-card", timeout=15000)

    cam_card = page.locator("#missing-list .action-card", has_text="Camera Roll").first
    if await cam_card.count() > 0:
        await cam_card.scroll_into_view_if_needed()
    else:
        await page.locator("#missing-list .action-card").first.scroll_into_view_if_needed()
    await asyncio.sleep(0.45)

    cut_start = time.monotonic() - rec_t0
    badge_sel = "#missing-list .action-card:has-text('Camera Roll') .badge"
    if await page.locator(badge_sel).count() > 0:
        await _glide_hover(page, badge_sel, nth=0, wait_ms=800)
    else:
        await _glide_hover(page, "#missing-list .badge", nth=0, wait_ms=800)
    await page.screenshot(path=str(QA_DIR / "qa_05b_becker_camera_roll.png"))

    mention_sel = "#missing-list .action-card:has-text('Camera Roll') button:has-text('Transcript')"
    if await page.locator(mention_sel).count() > 0:
        await _glide_and_click(page, mention_sel, nth=0, pre_ms=380, post_ms=1100)
        await page.screenshot(path=str(QA_DIR / "qa_05b_becker_sheet.png"))
        await _sleep_until(rec_t0 + cut_start, max(0.0, duration_s - 0.8))
        await _glide_and_click(page, ".sheet button:has-text('Done')", nth=0, pre_ms=260, post_ms=200)
    else:
        await _sleep_until(rec_t0 + cut_start, duration_s)

    await _sleep_until(rec_t0 + cut_start, duration_s + 0.35)
    clip = await _finalize_video(ctx, page, "05b_becker.webm")
    return {
        "clip": str(clip.relative_to(ROOT)),
        "start_s": round(cut_start, 3),
        "end_s": round(cut_start + duration_s, 3),
    }


async def capture_all_scenes() -> dict[str, Any]:
    if not MANIFEST_PATH.exists():
        raise FileNotFoundError(f"Run generate_voiceover.py first ({MANIFEST_PATH} missing)")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    dur_by_id = {sc["scene_id"]: float(sc["clip_duration_s"]) for sc in manifest["scenes"]}

    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    intro_html, outro_html = write_cards()

    server_proc = _ensure_server()
    clips_info: dict[str, Any] = {}

    try:
        async with async_playwright() as p:
            launch_kwargs: dict[str, Any] = {
                "headless": True,
                "args": ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--font-render-hinting=none"],
            }
            mac_chromium = Path("/Applications/Chromium.app/Contents/MacOS/Chromium")
            if sys.platform == "darwin" and mac_chromium.exists() and not os.getenv("PLAYWRIGHT_BROWSERS_PATH"):
                launch_kwargs["executable_path"] = str(mac_chromium)

            browser = await p.chromium.launch(**launch_kwargs)
            try:
                print("[Capture] Recording 01_intro card...")
                clips_info["01_intro"] = await _capture_card(
                    browser, intro_html, dur_by_id["01_intro"], "01_intro.webm", "qa_01_intro.png"
                )

                print("[Capture] Recording mobile UI workflow (demo_8q_kramer)...")
                rec_t0 = time.monotonic()
                ctx, page = await _new_recording_context(browser)
                await page.goto(BASE_URL, wait_until="networkidle")
                await page.wait_for_selector(".scenario-card", timeout=15000)
                await asyncio.sleep(0.3)

                s02_start = time.monotonic() - rec_t0
                s02_dur = dur_by_id["02_intake"]
                print(f"[Capture] Scene 02_intake ({s02_dur:.2f}s)...")
                await _glide_hover(page, ".scenario-card", nth=0, wait_ms=550)
                await page.screenshot(path=str(QA_DIR / "qa_02_intake.png"))
                await _glide_and_click(page, "details summary:has-text('Verify Arrival')", pre_ms=360, post_ms=300)
                await _glide_and_click(page, "button:has-text('Send 6-Digit')", pre_ms=360, post_ms=420)
                await _glide_and_click(page, "#otp-verify-btn", pre_ms=340, post_ms=380)
                await _sleep_until(rec_t0 + s02_start, max(0.0, s02_dur - 1.6))
                await _glide_and_click(page, "#btn-analyze", pre_ms=400, post_ms=200)
                await page.wait_for_selector("#view-2.active", timeout=90000)
                await page.wait_for_selector("#partner-pipeline .trace-card", timeout=15000)
                await _sleep_until(rec_t0 + s02_start, s02_dur)
                s02_end = time.monotonic() - rec_t0
                clips_info["02_intake"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s02_start, 3),
                    "end_s": round(s02_end, 3),
                }

                s03_start = time.monotonic() - rec_t0
                s03_dur = dur_by_id["03_hazards"]
                print(f"[Capture] Scene 03_hazards ({s03_dur:.2f}s)...")
                await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                await asyncio.sleep(0.5)
                await _glide_hover(page, "#partner-pipeline .trace-card", nth=0, wait_ms=850)
                await page.screenshot(path=str(QA_DIR / "qa_03_pipeline_hazards.png"))

                if await page.locator("#hazards-list .action-card").count() > 0:
                    await _glide_and_click(page, "#hazards-list .action-card >> nth=0 >> button:has-text('Gemini Photo')", pre_ms=420, post_ms=1300)
                    await page.screenshot(path=str(QA_DIR / "qa_03_sheet_asbestos.png"))
                    await _glide_and_click(page, ".sheet button:has-text('Done')", pre_ms=320, post_ms=300)
                    await _glide_and_click(page, "#hazards-list .action-card >> nth=0 >> button:has-text('Acknowledge')", pre_ms=340, post_ms=380)
                    if await page.locator("#hazards-list .action-card").count() > 1:
                        await _glide_hover(page, "#hazards-list .action-card >> nth=1 >> a.btn", wait_ms=750)

                await _sleep_until(rec_t0 + s03_start, s03_dur)
                s03_end = time.monotonic() - rec_t0
                clips_info["03_hazards"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s03_start, 3),
                    "end_s": round(s03_end, 3),
                }

                s04_start = time.monotonic() - rec_t0
                s04_dur = dur_by_id["04_conflicts_live"]
                print(f"[Capture] Scene 04_conflicts_live ({s04_dur:.2f}s)...")
                if await page.locator("#conflicts-list .action-card").count() > 0:
                    await page.locator("#conflicts-list .action-card").first.scroll_into_view_if_needed()
                    await asyncio.sleep(0.4)
                    await page.screenshot(path=str(QA_DIR / "qa_04_conflicts.png"))

                for _ in range(4):
                    keep_btns = page.locator("#conflicts-list button:has-text('Keep Photo')")
                    if await keep_btns.count() == 0:
                        break
                    await _glide_and_click(page, "#conflicts-list button:has-text('Keep Photo')", nth=0, pre_ms=320, post_ms=340)

                voice_btn = page.locator("#missing-list button:has-text('Gradium STT')")
                if await voice_btn.count() > 0:
                    await _glide_and_click(page, "#missing-list button:has-text('Gradium STT')", nth=0, pre_ms=360, post_ms=400)
                else:
                    await _glide_and_click(page, "#btn-sample-voice", pre_ms=360, post_ms=400)
                try:
                    await page.wait_for_function(
                        "() => !document.querySelector('#missing-list')?.innerText.includes('Roof pitch')",
                        timeout=15000,
                    )
                except Exception:
                    await asyncio.sleep(2.5)
                await asyncio.sleep(0.45)

                hak_btn = page.locator("#missing-list button:has-text('Sample HAK')")
                if await hak_btn.count() > 0:
                    await _glide_and_click(page, "#missing-list button:has-text('Sample HAK')", nth=0, pre_ms=360, post_ms=400)
                    try:
                        await page.wait_for_function(
                            "() => document.querySelector('#v2-kpis')?.innerText.includes('8/8')",
                            timeout=15000,
                        )
                    except Exception:
                        await asyncio.sleep(2.5)

                await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                await asyncio.sleep(0.55)
                await page.screenshot(path=str(QA_DIR / "qa_04_all_8_verified.png"))
                await _sleep_until(rec_t0 + s04_start, s04_dur)
                s04_end = time.monotonic() - rec_t0
                clips_info["04_conflicts_live"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s04_start, 3),
                    "end_s": round(s04_end, 3),
                }

                s05_total = dur_by_id["05_checklist_becker"]
                s05a_dur = round(s05_total * 0.48, 3)
                s05b_dur = round(s05_total - s05a_dur, 3)

                s05a_start = time.monotonic() - rec_t0
                print(f"[Capture] Scene 05a_full_checklist ({s05a_dur:.2f}s)...")
                await _glide_and_click(page, "#seg-full", pre_ms=360, post_ms=480)
                await page.screenshot(path=str(QA_DIR / "qa_05a_8q_checklist.png"))
                await page.evaluate("window.scrollTo({top: 460, behavior: 'smooth'})")
                await asyncio.sleep(1.4)
                await _sleep_until(rec_t0 + s05a_start, s05a_dur)
                s05a_end = time.monotonic() - rec_t0
                clips_info["05a_full_checklist"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s05a_start, 3),
                    "end_s": round(s05a_end, 3),
                }

                s06_start = time.monotonic() - rec_t0
                s06_dur = dur_by_id["06_analytics_inst_cust"]
                print(f"[Capture] Scene 06_analytics_inst_cust ({s06_dur:.2f}s)...")
                await _glide_and_click(page, "#nav-3", pre_ms=380, post_ms=650)
                await page.wait_for_selector("#view-3.active", timeout=15000)
                await page.wait_for_selector("#v3-content .svg-card svg", timeout=15000)
                await asyncio.sleep(0.6)
                await _glide_hover(page, "#v3-content .svg-card", wait_ms=950)
                await page.screenshot(path=str(QA_DIR / "qa_06_step3_installer.png"))
                await _sleep_until(rec_t0 + s06_start, s06_dur * 0.52)

                await _glide_and_click(page, "#an-customer", pre_ms=380, post_ms=650)
                await page.wait_for_selector("#v3-content .svg-card svg", timeout=15000)
                await _glide_hover(page, "#v3-content .svg-card", wait_ms=700)
                await _glide_and_click(page, "button:has-text('Send Homeowner SMS')", pre_ms=360, post_ms=600)
                await page.screenshot(path=str(QA_DIR / "qa_06_step3_customer.png"))
                await _sleep_until(rec_t0 + s06_start, s06_dur)
                s06_end = time.monotonic() - rec_t0
                clips_info["06_analytics_inst_cust"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s06_start, 3),
                    "end_s": round(s06_end, 3),
                }

                s07_start = time.monotonic() - rec_t0
                s07_dur = dur_by_id["07_final_bench_export"]
                print(f"[Capture] Scene 07_final_bench_export ({s07_dur:.2f}s)...")
                await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                await _glide_and_click(page, "#an-final_analysis", pre_ms=380, post_ms=700)
                await page.wait_for_selector("table.bench", timeout=15000)
                await _glide_hover(page, "table.bench", wait_ms=1300)
                await page.screenshot(path=str(QA_DIR / "qa_07_step3_benchmarks.png"))

                await _sleep_until(rec_t0 + s07_start, max(0.0, s07_dur - 3.6))
                await _glide_hover(page, "#export-card button.btn-primary", wait_ms=420)
                exp_txt = await page.locator("#export-card button.btn-primary").inner_text()
                exp_url = f"{BASE_URL}/api/visits/demo_8q_kramer/export-html" + ("" if "Export HTML" in exp_txt else "?draft=true")
                await page.goto(exp_url, wait_until="networkidle")
                await asyncio.sleep(0.45)
                await page.screenshot(path=str(QA_DIR / "qa_07_export_report.png"))
                await _sleep_until(rec_t0 + s07_start, s07_dur + 0.35)
                s07_end = time.monotonic() - rec_t0
                clips_info["07_final_bench_export"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s07_start, 3),
                    "end_s": round(s07_end, 3),
                }

                await _finalize_video(ctx, page, "kramer_live.webm")

                print(f"[Capture] Recording 05b_becker cutaway ({s05b_dur:.2f}s)...")
                clips_info["05b_becker"] = await _capture_becker_cutaway(browser, s05b_dur)

                print("[Capture] Recording 08_outro card...")
                clips_info["08_outro"] = await _capture_card(
                    browser, outro_html, dur_by_id["08_outro"], "08_outro.webm", "qa_08_outro.png"
                )
            finally:
                await browser.close()
    finally:
        if server_proc is not None:
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except Exception:
                server_proc.kill()

    CLIPS_MANIFEST_PATH.write_text(json.dumps(clips_info, indent=2), encoding="utf-8")
    print(f"[Capture] Done. Saved {CLIPS_MANIFEST_PATH}")
    return clips_info


def main() -> None:
    asyncio.run(capture_all_scenes())


if __name__ == "__main__":
    main()
