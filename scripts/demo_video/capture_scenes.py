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
VIEWPORT = {"width": 1920, "height": 1080}

# Capture-time-only smooth animated cursor + emerald click ripple + clean scroll helper
DIRECTOR_INIT_SCRIPT = r"""
(() => {
  if (window.__demoInstalled) return;
  window.__demoInstalled = true;

  function ensureOverlay() {
    if (document.getElementById('__demo_cursor')) return;
    const style = document.createElement('style');
    style.textContent = `
      html { scroll-behavior: smooth; }
      #__demo_cursor {
        position: fixed;
        left: 960px;
        top: 540px;
        width: 28px;
        height: 28px;
        pointer-events: none;
        z-index: 999999;
        transform: translate(-3px, -3px);
        transition: left 0.42s cubic-bezier(0.22, 1, 0.36, 1), top 0.42s cubic-bezier(0.22, 1, 0.36, 1), transform 0.12s ease;
        filter: drop-shadow(0 3px 6px rgba(15, 23, 42, 0.4));
      }
      .__demo_ripple {
        position: fixed;
        width: 18px;
        height: 18px;
        border-radius: 50%;
        border: 3px solid #10b981;
        background: rgba(16, 185, 129, 0.22);
        pointer-events: none;
        z-index: 999998;
        transform: translate(-50%, -50%) scale(0.4);
        animation: __demoRippleAnim 0.55s ease-out forwards;
      }
      @keyframes __demoRippleAnim {
        to { transform: translate(-50%, -50%) scale(2.8); opacity: 0; }
      }
    `;
    document.head.appendChild(style);
    const cur = document.createElement('div');
    cur.id = '__demo_cursor';
    cur.innerHTML = `<svg viewBox="0 0 28 28" width="28" height="28" xmlns="http://www.w3.org/2000/svg">
      <path d="M4 2 L4 22 L10 16.8 L14.5 25 L17.6 23.4 L13.2 15.3 L21.5 15.3 Z" fill="#0f172a" stroke="#ffffff" stroke-width="2" stroke-linejoin="round"/>
    </svg>`;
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
      cur.style.transform = 'translate(-3px, -3px) scale(0.84)';
      setTimeout(() => { cur.style.transform = 'translate(-3px, -3px) scale(1)'; }, 130);
      const r = document.createElement('div');
      r.className = '__demo_ripple';
      r.style.left = `${x}px`;
      r.style.top = `${y}px`;
      document.body.appendChild(r);
      setTimeout(() => r.remove(), 600);
    },
    setScroll(y) {
      window.scrollTo({ top: y, behavior: 'smooth' });
    }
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


async def _glide_and_click(page: Page, locator_str: str, nth: int = 0, pre_ms: int = 460, post_ms: int = 260) -> None:
    loc = page.locator(locator_str).nth(nth)
    await loc.wait_for(state="visible", timeout=15000)
    await loc.scroll_into_view_if_needed()
    await asyncio.sleep(0.18)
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


async def _glide_hover(page: Page, locator_str: str, nth: int = 0, wait_ms: int = 500) -> None:
    loc = page.locator(locator_str).nth(nth)
    if await loc.count() == 0:
        return
    await loc.scroll_into_view_if_needed()
    await asyncio.sleep(0.15)
    box = await loc.bounding_box()
    if box:
        cx = box["x"] + box["width"] * 0.5
        cy = box["y"] + box["height"] * 0.5
        await page.evaluate("([x, y]) => window.__demo && window.__demo.moveToPoint(x, y)", [cx, cy])
    await asyncio.sleep(wait_ms / 1000.0)


async def _new_recording_context(browser: Browser) -> tuple[BrowserContext, Page]:
    ctx = await browser.new_context(
        viewport=VIEWPORT,
        device_scale_factor=1,
        record_video_dir=str(CLIPS_DIR),
        record_video_size=VIEWPORT,
        accept_downloads=True,
    )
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
    ctx, page = await _new_recording_context(browser)
    await page.goto(html_path.as_uri(), wait_until="load")
    rec_start = time.monotonic()
    await asyncio.sleep(min(1.6, duration_s * 0.4))
    await page.screenshot(path=str(QA_DIR / qa_name))
    await _sleep_until(rec_start, duration_s + 0.35)
    clip = await _finalize_video(ctx, page, dest_name)
    return {"clip": str(clip.relative_to(ROOT)), "start_s": 0.0, "end_s": round(duration_s, 3)}


async def _capture_becker_cutaway(browser: Browser, duration_s: float) -> dict[str, Any]:
    """Separate clean recording of Mr. Becker (dev_02) highlighting Check Consultant Camera Roll First @ 09:11."""
    ctx, page = await _new_recording_context(browser)
    await page.goto(BASE_URL, wait_until="networkidle")
    await page.wait_for_selector(".scenario-card", timeout=15000)

    # Load and analyze Mr. Becker BEFORE timing window starts so cutaway opens cleanly on Step 2!
    await page.locator(".scenario-card").nth(1).click()
    await page.locator("#btn-analyze").click()
    await page.wait_for_selector("#step-2.active", timeout=60000)
    await page.wait_for_selector("#missing-list .action-card", timeout=15000)

    # Scroll straight to Missing Required Items where "Check Consultant Camera Roll First" badge sits
    await page.locator("#missing-list .action-card").first.scroll_into_view_if_needed()
    await asyncio.sleep(0.35)

    # Mark cutaway start relative to context boot via video elapsed estimate
    # Better: capture the cutaway in a SECOND clean context OR measure exact wall time from goto!
    # We'll measure exact time since context creation right now:
    await page.close()
    await ctx.close()

    # Wait: dev_02 is now cached on disk, so let's record cleanly starting right as we jump to Step 2 via instant reload?
    # Even better: open a recording context, load dev_02, note the exact timestamp `t_ready` when Step 2 is visible!
    rec_t0 = time.monotonic()
    ctx, page = await _new_recording_context(browser)
    await page.goto(BASE_URL, wait_until="networkidle")
    await page.wait_for_selector(".scenario-card", timeout=15000)
    await page.locator(".scenario-card").nth(1).click()
    await page.locator("#btn-analyze").click()
    await page.wait_for_selector("#step-2.active", timeout=60000)
    await page.wait_for_selector("#missing-list .action-card", timeout=15000)
    await page.locator("#missing-list .action-card").first.scroll_into_view_if_needed()
    await asyncio.sleep(0.45)

    cut_start = time.monotonic() - rec_t0
    await _glide_hover(page, "#missing-list .badge", nth=0, wait_ms=900)
    await page.screenshot(path=str(QA_DIR / "qa_05b_becker_camera_roll.png"))

    # Click "View Transcript Mention" if present to show the exact 09:11 spoken quote
    mention = page.locator("#missing-list .ev-chip")
    if await mention.count() > 0:
        await _glide_and_click(page, "#missing-list .ev-chip", nth=0, pre_ms=500, post_ms=1400)
        await page.screenshot(path=str(QA_DIR / "qa_05b_becker_drawer.png"))
        await asyncio.sleep(max(0.4, duration_s - (time.monotonic() - (rec_t0 + cut_start)) - 0.8))
        await _glide_and_click(page, ".drawer button", nth=0, pre_ms=300, post_ms=250)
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
                "args": [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                    "--font-render-hinting=none",
                ],
            }
            # Reuse macOS Chromium if running locally and Playwright default isn't installed
            mac_chromium = Path("/Applications/Chromium.app/Contents/MacOS/Chromium")
            if sys.platform == "darwin" and mac_chromium.exists() and not os.getenv("PLAYWRIGHT_BROWSERS_PATH"):
                launch_kwargs["executable_path"] = str(mac_chromium)

            browser = await p.chromium.launch(**launch_kwargs)
            try:
                # --- 01_intro ---
                print("[Capture] Recording 01_intro card...")
                clips_info["01_intro"] = await _capture_card(
                    browser, intro_html, dur_by_id["01_intro"], "01_intro.webm", "qa_01_intro.png"
                )

                # --- Continuous Live App Session for Mr. Krämer (02 -> 03 -> 04 -> 05a -> 06 -> 07) ---
                print("[Capture] Recording live app workflow (Mr. Krämer dev_03)...")
                rec_t0 = time.monotonic()
                ctx, page = await _new_recording_context(browser)
                await page.goto(BASE_URL, wait_until="networkidle")
                await page.wait_for_selector(".scenario-card", timeout=15000)
                await asyncio.sleep(0.3)

                # ---- Scene 02: Step 1 Intake + Vonage 2FA + Analyze ----
                s02_start = time.monotonic() - rec_t0
                s02_dur = dur_by_id["02_intake"]
                print(f"[Capture] Scene 02_intake ({s02_dur:.2f}s)...")
                await _glide_hover(page, ".scenario-card", nth=0, wait_ms=650)
                await page.screenshot(path=str(QA_DIR / "qa_02_intake.png"))
                await _glide_and_click(page, "button:has-text('Send 2FA Code')", pre_ms=500, post_ms=550)
                await _glide_and_click(page, "#otp-verify-btn", pre_ms=420, post_ms=550)
                await _sleep_until(rec_t0 + s02_start, max(0.0, s02_dur - 1.6))
                await _glide_and_click(page, "#btn-analyze", pre_ms=520, post_ms=200)
                await page.wait_for_selector("#step-2.active", timeout=60000)
                await page.wait_for_selector("#hazards-list .action-card", timeout=15000)
                await _sleep_until(rec_t0 + s02_start, s02_dur)
                s02_end = time.monotonic() - rec_t0
                clips_info["02_intake"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s02_start, 3),
                    "end_s": round(s02_end, 3),
                }

                # ---- Scene 03: Step 2 Hazards & Evidence Drawer ----
                s03_start = time.monotonic() - rec_t0
                s03_dur = dur_by_id["03_hazards"]
                print(f"[Capture] Scene 03_hazards ({s03_dur:.2f}s)...")
                await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                await asyncio.sleep(0.9)
                await _glide_hover(page, "#step2-kpis .kpi-card", nth=3, wait_ms=700)
                await page.screenshot(path=str(QA_DIR / "qa_03_hazards.png"))

                # Open corrugated asbestos photo in slide-over evidence drawer
                await _glide_and_click(page, "#hazards-list .action-card >> nth=0 >> .ev-chip", pre_ms=520, post_ms=1700)
                await page.screenshot(path=str(QA_DIR / "qa_03_drawer_asbestos.png"))
                await _glide_and_click(page, ".drawer button", pre_ms=420, post_ms=450)

                # Acknowledge hazard 1 & inspect meter cabinet photo
                await _glide_and_click(page, "#hazards-list .action-card >> nth=0 >> button:has-text('Acknowledge')", pre_ms=420, post_ms=550)
                if await page.locator("#hazards-list .action-card").count() > 1:
                    await _glide_and_click(page, "#hazards-list .action-card >> nth=1 >> .ev-chip", pre_ms=480, post_ms=1600)
                    await page.screenshot(path=str(QA_DIR / "qa_03_drawer_cabinet.png"))
                    await _glide_and_click(page, ".drawer button", pre_ms=380, post_ms=450)
                    await _glide_hover(page, "#hazards-list .action-card >> nth=1 >> a.badge", wait_ms=700)

                await _sleep_until(rec_t0 + s03_start, s03_dur)
                s03_end = time.monotonic() - rec_t0
                clips_info["03_hazards"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s03_start, 3),
                    "end_s": round(s03_end, 3),
                }

                # ---- Scene 04: Side-by-Side Conflicts (0 ms) + Live Photo + Gradium STT ----
                s04_start = time.monotonic() - rec_t0
                s04_dur = dur_by_id["04_conflicts_live"]
                print(f"[Capture] Scene 04_conflicts_live ({s04_dur:.2f}s)...")
                await page.locator("#conflicts-list .action-card").first.scroll_into_view_if_needed()
                await asyncio.sleep(0.7)
                await page.screenshot(path=str(QA_DIR / "qa_04_conflicts.png"))

                # Inspect photo evidence on first conflict
                first_conf_chips = page.locator("#conflicts-list .action-card").first.locator(".ev-chip")
                if await first_conf_chips.count() >= 1:
                    await _glide_and_click(page, "#conflicts-list .action-card >> nth=0 >> .ev-chip", nth=0, pre_ms=420, post_ms=1100)
                    await _glide_and_click(page, ".drawer button", pre_ms=320, post_ms=300)
                # Inspect transcript quote (proves apostrophe fix works!)
                if await first_conf_chips.count() >= 2:
                    await _glide_and_click(page, "#conflicts-list .action-card >> nth=0 >> .ev-chip", nth=1, pre_ms=420, post_ms=1100)
                    await page.screenshot(path=str(QA_DIR / "qa_04_transcript_drawer.png"))
                    await _glide_and_click(page, ".drawer button", pre_ms=320, post_ms=300)

                # Resolve all remaining conflicts in 0 ms via Keep Photo
                for _ in range(5):
                    keep_btns = page.locator("#conflicts-list button:has-text('Keep Photo')")
                    if await keep_btns.count() == 0:
                        break
                    await _glide_and_click(page, "#conflicts-list button:has-text('Keep Photo')", nth=0, pre_ms=380, post_ms=450)

                # Attach HAK 3x63A sample photo + upload real wall penetration photo for remaining missing slots
                if await page.locator("#missing-list .action-card").count() > 0:
                    await page.locator("#missing-list .action-card").first.scroll_into_view_if_needed()
                    await asyncio.sleep(0.35)
                    attach_btn = page.locator("#missing-list button:has-text('Attach Sample Photo')")
                    if await attach_btn.count() > 0:
                        await _glide_and_click(page, "#missing-list button:has-text('Attach Sample Photo')", nth=0, pre_ms=420, post_ms=1100)

                # If Wall penetration photo slot still open, upload real edge_04 wall penetration photo
                wall_photo = ROOT / "data" / "generated_images" / "edge_04_wall_penetration_inside_cellar.jpg"
                if wall_photo.exists() and await page.locator("#missing-list input[type='file']").count() > 0:
                    await _glide_hover(page, "#missing-list label.btn", nth=0, wait_ms=350)
                    await page.locator("#missing-list input[type='file']").first.set_input_files(str(wall_photo))
                    await asyncio.sleep(1.5)

                # Upload live Gradium STT voice note from Quick Capture strip
                voice_wav = ROOT / "data" / "demo_voice_note.wav"
                if voice_wav.exists():
                    await page.locator(".capture-strip").scroll_into_view_if_needed()
                    await _glide_hover(page, ".capture-strip label:has-text('Voice Note')", wait_ms=420)
                    try:
                        await page.locator(".capture-strip input[accept*='audio']").set_input_files(str(voice_wav))
                        # Wait briefly for Gradium STT toast update
                        await asyncio.sleep(2.4)
                    except Exception as exc:
                        print(f"[Capture] Gradium voice note upload skipped cleanly: {exc}")

                await page.screenshot(path=str(QA_DIR / "qa_04_after_fixes.png"))
                await _sleep_until(rec_t0 + s04_start, s04_dur)
                s04_end = time.monotonic() - rec_t0
                clips_info["04_conflicts_live"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s04_start, 3),
                    "end_s": round(s04_end, 3),
                }

                # ---- Scene 05a: Full Reonic Checklist (first ~45% of scene 05; 05b Becker cutaway takes ~55%) ----
                s05_total = dur_by_id["05_checklist_becker"]
                s05a_dur = round(s05_total * 0.44, 3)
                s05b_dur = round(s05_total - s05a_dur, 3)

                s05a_start = time.monotonic() - rec_t0
                print(f"[Capture] Scene 05a_full_checklist ({s05a_dur:.2f}s)...")
                await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                await asyncio.sleep(0.35)
                await _glide_and_click(page, "#tab-full-btn", pre_ms=420, post_ms=550)
                await page.screenshot(path=str(QA_DIR / "qa_05a_full_checklist.png"))
                await page.evaluate("window.scrollTo({top: 520, behavior: 'smooth'})")
                await asyncio.sleep(1.5)
                await page.evaluate("window.scrollTo({top: 1120, behavior: 'smooth'})")
                await _sleep_until(rec_t0 + s05a_start, s05a_dur)
                s05a_end = time.monotonic() - rec_t0
                clips_info["05a_full_checklist"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s05a_start, 3),
                    "end_s": round(s05a_end, 3),
                }

                # ---- Scene 06: Step 3 Installer Analytics + Customer Summary ----
                s06_start = time.monotonic() - rec_t0
                s06_dur = dur_by_id["06_analytics_inst_cust"]
                print(f"[Capture] Scene 06_analytics_inst_cust ({s06_dur:.2f}s)...")
                await _glide_and_click(page, "#footer-right button", pre_ms=450, post_ms=700)
                await page.wait_for_selector("#step-3.active", timeout=15000)
                await page.wait_for_selector("#step3-content .svg-frame svg", timeout=15000)
                await asyncio.sleep(0.8)
                await _glide_hover(page, "#step3-content .svg-frame", wait_ms=1200)
                await page.screenshot(path=str(QA_DIR / "qa_06_step3_installer.png"))
                await _sleep_until(rec_t0 + s06_start, s06_dur * 0.52)

                # Switch to Customer Summary + open Vonage SMS preview
                await _glide_and_click(page, "#an-tab-customer", pre_ms=450, post_ms=800)
                await page.wait_for_selector("#step3-content .svg-frame svg", timeout=15000)
                await _glide_hover(page, "#step3-content .svg-frame", wait_ms=800)
                await _glide_and_click(page, "button:has-text('Send Summary')", pre_ms=420, post_ms=700)
                await page.screenshot(path=str(QA_DIR / "qa_06_step3_customer.png"))
                await _sleep_until(rec_t0 + s06_start, s06_dur)
                s06_end = time.monotonic() - rec_t0
                clips_info["06_analytics_inst_cust"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s06_start, 3),
                    "end_s": round(s06_end, 3),
                }

                # ---- Scene 07: Step 3 Final Analysis & Benchmarks + Export JSON ----
                s07_start = time.monotonic() - rec_t0
                s07_dur = dur_by_id["07_final_bench_export"]
                print(f"[Capture] Scene 07_final_bench_export ({s07_dur:.2f}s)...")
                await page.evaluate("window.scrollTo({top: 0, behavior: 'smooth'})")
                await _glide_and_click(page, "#an-tab-final_analysis", pre_ms=450, post_ms=850)
                await page.wait_for_selector(".bench-table", timeout=15000)
                await _glide_hover(page, ".bench-table", wait_ms=1400)
                await page.screenshot(path=str(QA_DIR / "qa_07_step3_benchmarks.png"))

                await _sleep_until(rec_t0 + s07_start, max(0.0, s07_dur - 3.2))
                # Click Export JSON for Planner if unlocked (hover otherwise)
                export_btn = page.locator("#footer-right button")
                if not await export_btn.is_disabled():
                    async with page.expect_download(timeout=5000) as _:
                        await _glide_and_click(page, "#footer-right button", pre_ms=520, post_ms=900)
                else:
                    await _glide_hover(page, "#footer-right button", wait_ms=900)
                await page.screenshot(path=str(QA_DIR / "qa_07_export_done.png"))
                await _sleep_until(rec_t0 + s07_start, s07_dur + 0.35)
                s07_end = time.monotonic() - rec_t0
                clips_info["07_final_bench_export"] = {
                    "clip": "data/demo_video/clips/kramer_live.webm",
                    "start_s": round(s07_start, 3),
                    "end_s": round(s07_end, 3),
                }

                await _finalize_video(ctx, page, "kramer_live.webm")

                # --- Scene 05b: Mr. Becker (dev_02) Camera-Roll Cutaway ---
                print(f"[Capture] Recording 05b_becker cutaway ({s05b_dur:.2f}s)...")
                clips_info["05b_becker"] = await _capture_becker_cutaway(browser, s05b_dur)

                # --- 08_outro ---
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
