"""Pre-generate F13 Espresso SVG diagrams sequentially (>= 1s apart, <= 2 req/s)
so the live UI and 2-minute Loom demo render in 0 ms with ZERO live F13 API calls."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.integrations import DIAGRAMS_DIR, generate_f13_svg
from app.main import DATASET_DIR, RESULTS_FILE, get_checklist_or_404, save_visit
from app.pipeline import run_visit_pipeline
from app.rules import build_f13_diagram_spec, compute_visit_analytics
from app.schemas import VisitState

FEATURED_CASES = [
    ("dev", "dev_03_asbestos_and_conflicts"),
    ("dev", "dev_02_becker_full_visit"),
    ("holdout", "holdout_02_ood_denkmalschutz_slate"),
    ("holdout", "holdout_03_ood_fernwaerme_rowhouse"),
]
KINDS = ("installer", "customer", "final_analysis")


async def main() -> None:
    bench = json.loads(RESULTS_FILE.read_text()) if RESULTS_FILE.exists() else None
    total_live = 0
    for split, case_id in FEATURED_CASES:
        inp = DATASET_DIR / split / case_id / "visit_input.json"
        if not inp.exists():
            print(f"[SKIP] Missing {inp}")
            continue
        state = VisitState.model_validate_json(inp.read_text())
        cl = get_checklist_or_404(state.checklist_id)
        # Uses cached Gemini/Tavily results -> fast
        state = await run_visit_pipeline(state, cl)
        save_visit(state)
        analytics = compute_visit_analytics(cl, state, benchmark=bench)

        for kind in KINDS:
            diag_path = DIAGRAMS_DIR / f"f13_{state.visit_id}_{kind}.svg"
            if diag_path.exists() and "<svg" in diag_path.read_text(encoding="utf-8"):
                print(f"[CACHED] {diag_path.name}")
                continue
            prompt, fallback = build_f13_diagram_spec(kind, state, analytics)
            t0 = time.monotonic()
            res = generate_f13_svg(prompt, fallback, diagram_path=diag_path, allow_live=True)
            dt = time.monotonic() - t0
            print(f"[{res['source'].upper()}] {diag_path.name} ({dt:.1f}s, {len(res['svg'])} chars)")
            if res["source"] == "f13_espresso" and not res.get("cached"):
                total_live += 1
                time.sleep(1.0)  # Respect 2 calls/sec limit with comfortable margin

    print(f"Done. Pre-generated diagrams saved in {DIAGRAMS_DIR} (live F13 calls made: {total_live}).")


if __name__ == "__main__":
    asyncio.run(main())
